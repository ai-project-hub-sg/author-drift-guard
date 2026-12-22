#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""author-drift-guard Python core.

Implements the contract v2 candidate behavior for the pre-push hook.
Only Python standard library modules are used.
"""

from __future__ import print_function

import datetime
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

EVENT_BEGIN = "-----BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----"
EVENT_END = "-----END AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----"
MECHANISM_ID = "author-drift-guard"
CONFIG_FILENAME = "author-drift-guard.json"
ZERO_LENGTHS = (40, 64)
EMAIL_SHAPE_RE = re.compile(r"^[^@\s]+@[^@\s]+$")
EMAIL_TOKEN_RE = re.compile(r"[^\s<>]+@[^\s<>]+")
PATH_OR_URL_TOKEN_RE = re.compile(r'[^\s<>()\[\]{}"，。；、]*[\\/][^\s<>()\[\]{}"，。；、]*')
LEGACY_POLICIES = {
    "允许任意贡献者推送": "allow_any",
    "push 前必须统一作者": "require_unify",
    "每次单独询问": "ask_each_time",
}
DISPOSITIONS = {
    "1": "放行并留痕",
    "2": "加入 roster 后放行",
    "3": "统一改写后重推",
    "4": "本次不推",
}
BLOCKING_DISPOSITIONS = {"加入 roster 后放行", "统一改写后重推", "本次不推"}


class GuardError(Exception):
    """Base error with a user-facing message."""

    exit_code = 1

    def __init__(self, message: str) -> None:
        super(GuardError, self).__init__(message)
        self.message = message


class StructuralError(GuardError):
    """Configuration, roster, or constraint-structure error."""


class RuntimeFailure(GuardError):
    """Git/runtime failure that must fail closed."""


@dataclass
class Mechanism:
    identifier: str
    version: str


@dataclass
class ToolConfig:
    mode: str  # "config" or "legacy"
    policy: str = "ask_each_time"
    identity_mechanism: Optional[str] = None
    transition_state: bool = False
    roster_format: Optional[str] = None
    roster_path: Optional[str] = None
    decision_log_path: Optional[str] = None
    decision_log_section: Optional[str] = None
    decision_ref: Optional[str] = None


@dataclass
class Roster:
    full_identities: Set[str] = field(default_factory=set)
    email_only: Set[str] = field(default_factory=set)
    source: Optional[str] = None

    def contains(self, author: str) -> bool:
        if author in self.full_identities:
            return True
        email = extract_author_email(author)
        return bool(email and email in self.email_only)


@dataclass
class PushUpdate:
    local_ref: str
    local_sha: str
    remote_ref: str
    remote_sha: str


@dataclass
class ScanResult:
    updates: List[PushUpdate]
    refs: List[str]
    tips: List[str]
    commit_count: int
    authors: Counter
    remote_name: Optional[str]
    degraded_url_push: bool
    baseline_available: bool
    baseline_authors: Set[str]
    outside_roster: List[str]
    baseline_mismatch: List[str]
    legal_identity: Optional[str]
    roster: Roster
    config: ToolConfig
    notices: List[str]
    scan_warnings: List[str]
    degraded_stale_view: bool = False


class DuplicateKeyError(ValueError):
    pass


def text_of(data: bytes) -> str:
    return data.decode("utf-8", "surrogateescape")


def print_err(message: str) -> None:
    try:
        print(message, file=sys.stderr)
    except UnicodeEncodeError:
        print(message.encode("utf-8", "replace").decode("utf-8", "replace"), file=sys.stderr)


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def run_git(repo: Path, args: Sequence[str], allow_failure: bool = False) -> subprocess.CompletedProcess:
    cmd = ["git"] + list(args)
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except OSError as exc:
        raise RuntimeFailure("无法执行 git：%s" % exc)
    if proc.returncode != 0 and not allow_failure:
        stderr = text_of(proc.stderr).strip()
        stdout = text_of(proc.stdout).strip()
        detail = stderr or stdout or "exit code %s" % proc.returncode
        raise RuntimeFailure("git %s 失败：%s" % (" ".join(args), detail))
    return proc


def git_text(repo: Path, args: Sequence[str], allow_failure: bool = False) -> str:
    return text_of(run_git(repo, args, allow_failure=allow_failure).stdout)


def discover_repo() -> Tuple[Path, Path]:
    proc = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        detail = text_of(proc.stderr).strip() or "not a git repository"
        raise RuntimeFailure("无法定位仓库根目录：%s" % detail)
    root = Path(text_of(proc.stdout).strip()).resolve()

    proc = subprocess.run(
        ["git", "rev-parse", "--git-common-dir"],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        detail = text_of(proc.stderr).strip() or "git common dir unavailable"
        raise RuntimeFailure("无法定位 git common dir：%s" % detail)
    common_raw = text_of(proc.stdout).strip()
    common = Path(common_raw)
    if not common.is_absolute():
        common = (root / common).resolve()
    else:
        common = common.resolve()
    return root, common


def find_mechanism_file() -> Path:
    here = Path(__file__).resolve().parent
    candidates = [here / "mechanism.json", here.parent / "mechanism.json"]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise RuntimeFailure("找不到 mechanism.json；安装 payload 不完整或源码布局被破坏")


def load_mechanism() -> Mechanism:
    path = find_mechanism_file()
    try:
        data = json.loads(path.read_bytes().decode("utf-8-sig"))
    except Exception as exc:
        raise RuntimeFailure("mechanism.json 不可解析：%s" % exc)
    if not isinstance(data, dict) or data.get("id") != MECHANISM_ID or not isinstance(data.get("version"), str):
        raise RuntimeFailure("mechanism.json 缺少有效 id/version")
    return Mechanism(identifier=data["id"], version=data["version"])


def strict_json_loads(raw: str, what: str):
    def no_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise DuplicateKeyError("%s 含重复 JSON 字段：%s" % (what, key))
            result[key] = value
        return result

    def no_constant(value):
        raise StructuralError("%s 含非法 JSON 常量：%s" % (what, value))

    try:
        return json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=no_constant)
    except (DuplicateKeyError, StructuralError):
        raise
    except Exception as exc:
        raise StructuralError("%s 不是合法 JSON：%s" % (what, exc))


def is_nonempty_string(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_relative_path(value: str, field_name: str) -> str:
    if not is_nonempty_string(value):
        raise StructuralError("%s 必须是非空字符串" % field_name)
    if "\x00" in value:
        raise StructuralError("%s 不得包含 NUL 字符" % field_name)
    if "\\" in value:
        raise StructuralError("%s 必须使用 '/' 作为路径分隔符，不得使用反斜杠" % field_name)
    if value.startswith("/") or value.startswith("~"):
        raise StructuralError("%s 必须是相对仓库根的路径，不得是绝对路径" % field_name)
    if re.match(r"^[A-Za-z]:", value):
        raise StructuralError("%s 不得使用 Windows 盘符路径" % field_name)
    parts = value.split("/")
    if any(part in ("", ".", "..") for part in parts):
        raise StructuralError("%s 路径段不能为空、'.' 或 '..'" % field_name)
    return value


def realpath_inside(root: Path, rel: str) -> Path:
    root_real = Path(os.path.normcase(os.path.realpath(str(root))))
    target_real = Path(os.path.normcase(os.path.realpath(str(root / rel))))
    try:
        common = os.path.commonpath([str(root_real), str(target_real)])
    except ValueError:
        raise StructuralError("路径 %s 解析后跳出仓库根" % rel)
    if os.path.normcase(common) != str(root_real):
        raise StructuralError("路径 %s 解析后跳出仓库根" % rel)
    return target_real


def validate_object_keys(obj, allowed: Set[str], required: Set[str], what: str) -> None:
    if not isinstance(obj, dict):
        raise StructuralError("%s 必须是对象" % what)
    unknown = sorted(set(obj) - allowed)
    if unknown:
        raise StructuralError("%s 含未知字段：%s" % (what, ", ".join(unknown)))
    missing = sorted(required - set(obj))
    if missing:
        raise StructuralError("%s 缺必填字段：%s" % (what, ", ".join(missing)))


def load_config_file(root: Path) -> ToolConfig:
    path = root / CONFIG_FILENAME
    if not path.exists():
        return ToolConfig(mode="legacy")
    try:
        raw = path.read_bytes().decode("utf-8-sig")
    except Exception as exc:
        raise StructuralError("author-drift-guard.json 不可读或不是 UTF-8：%s" % exc)
    try:
        data = strict_json_loads(raw, "author-drift-guard.json")
    except DuplicateKeyError as exc:
        raise StructuralError(str(exc))

    validate_object_keys(
        data,
        {"version", "identity_mechanism", "transition_state", "policy", "roster", "decision_log", "decision_ref"},
        {"version", "identity_mechanism", "decision_log"},
        "author-drift-guard.json",
    )
    if type(data.get("version")) is not int or data["version"] != 1:
        raise StructuralError("author-drift-guard.json version 必须是整数 1")
    mechanism = data.get("identity_mechanism")
    if mechanism not in ("repo-local-config", "per-commit-c", "equivalent"):
        raise StructuralError("identity_mechanism 必须是 repo-local-config / per-commit-c / equivalent")
    transition = data.get("transition_state", False)
    if not isinstance(transition, bool):
        raise StructuralError("transition_state 必须是 boolean")
    policy = data.get("policy", "ask_each_time")
    if policy not in ("allow_any", "require_unify", "ask_each_time"):
        raise StructuralError("policy 必须是 allow_any / require_unify / ask_each_time")
    if transition and mechanism != "repo-local-config":
        raise StructuralError("transition_state=true 只允许与 repo-local-config 组合")

    decision_ref = data.get("decision_ref")
    if decision_ref is not None and not is_nonempty_string(decision_ref):
        raise StructuralError("decision_ref 若非提供必须是非空字符串")
    if mechanism == "equivalent" and not decision_ref:
        raise StructuralError("identity_mechanism=equivalent 时 decision_ref 必填")

    decision_log = data["decision_log"]
    validate_object_keys(decision_log, {"path", "section"}, {"path", "section"}, "decision_log")
    decision_path = validate_relative_path(decision_log["path"], "decision_log.path")
    if not is_nonempty_string(decision_log["section"]):
        raise StructuralError("decision_log.section 必须是非空字符串")

    roster_format = None
    roster_path = None
    if "roster" in data:
        roster = data["roster"]
        validate_object_keys(roster, {"format", "path"}, {"format", "path"}, "roster")
        roster_format = roster["format"]
        if roster_format not in ("agents-md-legacy-lines", "identity-roster-jsonl-v1"):
            raise StructuralError("roster.format 必须是 agents-md-legacy-lines / identity-roster-jsonl-v1")
        roster_path = validate_relative_path(roster["path"], "roster.path")
        roster_real = realpath_inside(root, roster_path)
        if not roster_real.exists():
            raise StructuralError("roster.path 指向的文件不存在：%s" % roster_path)

    return ToolConfig(
        mode="config",
        policy=policy,
        identity_mechanism=mechanism,
        transition_state=transition,
        roster_format=roster_format,
        roster_path=roster_path,
        decision_log_path=decision_path,
        decision_log_section=decision_log["section"],
        decision_ref=decision_ref,
    )


def strip_legacy_comment(value: str) -> str:
    return re.sub(r"\s+#.*$", "", value).strip()


def extract_author_email(author: str) -> Optional[str]:
    if not author.endswith(">") or "<" not in author:
        return None
    return author.rsplit("<", 1)[1][:-1]


def parse_roster_value(value: str) -> Tuple[str, str]:
    value = strip_legacy_comment(value)
    if not value:
        return ("invalid", "空 roster 行")
    if EMAIL_SHAPE_RE.match(value):
        return ("email", value)
    match = re.match(r"^(.+?)\s*<([^<>\s]+@[^<>\s]+)>$", value)
    if match:
        name = match.group(1).strip()
        email = match.group(2).strip()
        if name and EMAIL_SHAPE_RE.match(email):
            return ("full", "%s <%s>" % (name, email))
    return ("invalid", value)


@dataclass
class FileScan:
    relpath: str
    exists: bool
    marker_errors: List[str] = field(default_factory=list)
    policies: List[str] = field(default_factory=list)
    roster_full: Set[str] = field(default_factory=set)
    roster_email_only: Set[str] = field(default_factory=set)
    roster_line_count: int = 0
    invalid_roster: List[str] = field(default_factory=list)
    email_violations: List[str] = field(default_factory=list)
    outside_roster_lines: int = 0


def constraint_regions(lines: List[str], relpath: str) -> Tuple[List[Tuple[int, str]], List[str], bool]:
    begin_lines = [i for i, line in enumerate(lines, 1) if "CONSTRAINTS:BEGIN" in line]
    end_lines = [i for i, line in enumerate(lines, 1) if "CONSTRAINTS:END" in line]
    errors = []
    constraint_lines = []
    has_markers = bool(begin_lines or end_lines)
    if has_markers:
        in_block = False
        for lineno, line in enumerate(lines, 1):
            has_begin = "CONSTRAINTS:BEGIN" in line
            has_end = "CONSTRAINTS:END" in line
            if has_begin and in_block:
                errors.append("%s:%d CONSTRAINTS 标记嵌套" % (relpath, lineno))
            if has_end and not in_block:
                errors.append("%s:%d CONSTRAINTS:END 没有对应 BEGIN" % (relpath, lineno))
            if has_begin and not in_block:
                in_block = True
            if in_block:
                constraint_lines.append((lineno, line))
            if has_end and in_block:
                in_block = False
        if in_block:
            errors.append("%s CONSTRAINTS:BEGIN 未闭合" % relpath)

    legacy_lines = []
    for idx, line in enumerate(lines):
        if "贡献者身份约定" not in line and "Author Identity Policy" not in line:
            continue
        start = idx
        block_lines = []
        # Include the heading line itself, then contiguous blockquote lines.
        block_lines.append((start + 1, lines[start]))
        j = idx + 1
        while j < len(lines) and lines[j].lstrip().startswith(">"):
            block_lines.append((j + 1, lines[j]))
            j += 1
        legacy_lines.extend(block_lines)

    regions = []
    seen = set()
    for item in sorted(constraint_lines + legacy_lines, key=lambda entry: entry[0]):
        if item[0] not in seen:
            regions.append(item)
            seen.add(item[0])
    return regions, errors, has_markers


def unquote_line(line: str) -> str:
    stripped = line.lstrip()
    if stripped.startswith(">"):
        stripped = stripped[1:].lstrip()
    return stripped


def scan_identity_file(root: Path, relpath: str) -> FileScan:
    result = FileScan(relpath=relpath, exists=False)
    path = root / relpath
    if not path.exists():
        return result
    result.exists = True
    try:
        raw = path.read_bytes().decode("utf-8-sig")
    except Exception as exc:
        result.marker_errors.append("%s 不可读或不是 UTF-8：%s" % (relpath, exc))
        return result

    lines = raw.splitlines()
    regions, marker_errors, _ = constraint_regions(lines, relpath)
    result.marker_errors.extend(marker_errors)
    region_line_numbers = {lineno for lineno, _ in regions}

    for lineno, raw_line in regions:
        content = unquote_line(raw_line).strip()
        if "约定：" in content:
            after = strip_legacy_comment(content.split("约定：", 1)[1])
            if after in LEGACY_POLICIES:
                result.policies.append(LEGACY_POLICIES[after])
        if "允许身份：" in content:
            result.roster_line_count += 1
            value = content.split("允许身份：", 1)[1]
            kind, parsed = parse_roster_value(value)
            if kind == "full":
                result.roster_full.add(parsed)
            elif kind == "email":
                result.roster_email_only.add(parsed)
            else:
                result.invalid_roster.append("%s:%d 非法 roster 行：%s" % (relpath, lineno, parsed))
            continue
        if EMAIL_TOKEN_RE.search(content):
            result.email_violations.append("%s:%d 约束区/legacy 身份块含 email 形 token" % (relpath, lineno))

    for lineno, raw_line in enumerate(lines, 1):
        if lineno not in region_line_numbers and "允许身份：" in raw_line:
            result.outside_roster_lines += 1
    return result


def parse_jsonl_roster(path: Path, relpath: str) -> Roster:
    if not path.exists():
        raise StructuralError("JSONL roster 文件不存在：%s" % relpath)
    try:
        raw_bytes = path.read_bytes()
        raw = raw_bytes.decode("utf-8-sig")
    except Exception as exc:
        raise StructuralError("JSONL roster 不可读或不是 UTF-8：%s" % exc)
    lines = raw.splitlines()
    if not lines:
        raise StructuralError("JSONL roster 为空：%s" % relpath)
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            raise StructuralError("JSONL roster 第 %d 行是空行/空白行" % lineno)

    def parse_line(line: str, lineno: int):
        try:
            return strict_json_loads(line, "JSONL roster 第 %d 行" % lineno)
        except DuplicateKeyError as exc:
            raise StructuralError(str(exc))
        except StructuralError as exc:
            raise StructuralError(str(exc))

    first = parse_line(lines[0], 1)
    if not isinstance(first, dict) or set(first.keys()) != {"_meta"}:
        raise StructuralError("JSONL roster 首行必须是只含 _meta 的对象")
    meta = first["_meta"]
    validate_object_keys(meta, {"format", "version", "authority", "mutation_policy"}, {"format", "version", "authority", "mutation_policy"}, "JSONL roster _meta")
    if meta["format"] != "identity-roster":
        raise StructuralError("JSONL roster _meta.format 必须是 identity-roster")
    if type(meta["version"]) is not int or meta["version"] != 1:
        raise StructuralError("JSONL roster _meta.version 必须是整数 1")
    if not is_nonempty_string(meta["authority"]):
        raise StructuralError("JSONL roster _meta.authority 必须是非空字符串")
    if not is_nonempty_string(meta["mutation_policy"]):
        raise StructuralError("JSONL roster _meta.mutation_policy 必须是非空字符串")

    roster = Roster(source=relpath)
    seen = set()
    for lineno, line in enumerate(lines[1:], 2):
        obj = parse_line(line, lineno)
        if not isinstance(obj, dict):
            raise StructuralError("JSONL roster 第 %d 行必须是对象" % lineno)
        if "_meta" in obj:
            raise StructuralError("JSONL roster 第 %d 行数据行不得含 _meta" % lineno)
        validate_object_keys(obj, {"name", "email", "context", "added"}, {"name", "email"}, "JSONL roster 第 %d 行" % lineno)
        name = obj["name"]
        email = obj["email"]
        if not is_nonempty_string(name) or not is_nonempty_string(email):
            raise StructuralError("JSONL roster 第 %d 行 name/email 必须是非空字符串" % lineno)
        if not EMAIL_SHAPE_RE.match(email):
            raise StructuralError("JSONL roster 第 %d 行 email 形非法" % lineno)
        for optional in ("context", "added"):
            if optional in obj and not isinstance(obj[optional], str):
                raise StructuralError("JSONL roster 第 %d 行 %s 必须是字符串" % (lineno, optional))
        identity = "%s <%s>" % (name, email)
        key = (name, email)
        if key in seen:
            raise StructuralError("JSONL roster 第 %d 行重复身份条目" % lineno)
        seen.add(key)
        roster.full_identities.add(identity)
    return roster


def validate_repo_local_config(root: Path, config: ToolConfig) -> List[str]:
    notices = []
    if config.mode != "config" or config.identity_mechanism != "repo-local-config":
        return notices
    if config.transition_state:
        notices.append("迁移提示：transition_state=true，repo-local user.* 硬检查暂时跳过；请尽快完成迁移。")
        return notices
    missing = []
    for key in ("user.name", "user.email"):
        proc = run_git(root, ["config", "--local", "--get", key], allow_failure=True)
        value = text_of(proc.stdout).strip()
        if proc.returncode != 0 or not value:
            missing.append(key)
    if missing:
        raise StructuralError("identity_mechanism=repo-local-config 但缺少本地配置：%s" % ", ".join(missing))
    return notices


def load_roster_and_validate(root: Path, config: ToolConfig) -> Tuple[Roster, List[str]]:
    notices = []
    files = ["AGENTS.md", "AGENTS.override.md"]
    if config.mode == "config" and config.roster_format == "agents-md-legacy-lines" and config.roster_path:
        if config.roster_path not in files:
            files.append(config.roster_path)
    scans = {}
    for relpath in files:
        scans[relpath] = scan_identity_file(root, relpath)

    errors = []
    for scan in scans.values():
        errors.extend(scan.marker_errors)
        errors.extend(scan.invalid_roster)
        errors.extend(scan.email_violations)

    roster = Roster()
    if config.mode == "legacy":
        roster_files = [scan.relpath for scan in scans.values() if scan.roster_line_count]
        if len(roster_files) > 1:
            errors.append("legacy roster 存在多个权威位置：%s" % ", ".join(sorted(roster_files)))
        elif len(roster_files) == 1:
            scan = scans[roster_files[0]]
            roster.full_identities.update(scan.roster_full)
            roster.email_only.update(scan.roster_email_only)
            roster.source = scan.relpath
        policy_counts = {scan.relpath: len(scan.policies) for scan in scans.values() if scan.policies}
        for relpath, count in policy_counts.items():
            if count > 1:
                errors.append("%s 含多个 legacy policy" % relpath)
        override = scans.get("AGENTS.override.md")
        base = scans.get("AGENTS.md")
        if override and len(override.policies) == 1:
            config.policy = override.policies[0]
        elif base and len(base.policies) == 1:
            config.policy = base.policies[0]
        else:
            config.policy = "ask_each_time"
        total_outside = sum(scan.outside_roster_lines for scan in scans.values())
        if total_outside:
            notices.append("提示：检测到约束区/legacy 块外的 `允许身份：` 行；legacy 模式不会把它纳入 roster。")
        notices.append("迁移提示：当前处于 legacy fallback；contract v2 推荐使用 author-drift-guard.json + 机器可读 roster。")
    else:
        all_roster_files = [scan.relpath for scan in scans.values() if scan.roster_line_count]
        if config.roster_format == "identity-roster-jsonl-v1":
            if all_roster_files:
                errors.append("配置已声明 JSONL roster，AGENTS/legacy 文件中的 roster 行构成多权威：%s" % ", ".join(sorted(all_roster_files)))
            roster = parse_jsonl_roster(realpath_inside(root, config.roster_path), config.roster_path)
        elif config.roster_format == "agents-md-legacy-lines":
            declared = config.roster_path
            outside = [rel for rel in all_roster_files if rel != declared]
            if outside:
                errors.append("配置已声明 legacy roster 文件 %s，其他文件中的 roster 行构成多权威：%s" % (declared, ", ".join(sorted(outside))))
            scan = scans.get(declared)
            if scan is None:
                scan = scan_identity_file(root, declared)
                errors.extend(scan.marker_errors)
                errors.extend(scan.invalid_roster)
                errors.extend(scan.email_violations)
            roster.full_identities.update(scan.roster_full)
            roster.email_only.update(scan.roster_email_only)
            roster.source = declared
            if not scan.exists:
                errors.append("配置声明的 legacy roster 文件不存在：%s" % declared)
        else:
            if all_roster_files:
                errors.append("配置未声明 roster，但检测到 AGENTS/legacy roster 行：%s" % ", ".join(sorted(all_roster_files)))

    if errors:
        raise StructuralError("身份治理结构错误：\n- " + "\n- ".join(errors))
    return roster, notices


def parse_push_updates(input_text: str) -> List[PushUpdate]:
    updates = []
    for lineno, line in enumerate(input_text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 4:
            raise RuntimeFailure("pre-push stdin 第 %d 行格式非法" % lineno)
        local_ref, local_sha, remote_ref, remote_sha = parts
        for label, oid in (("local", local_sha), ("remote", remote_sha)):
            if len(oid) not in ZERO_LENGTHS or not re.match(r"^[0-9a-f]+$", oid):
                raise RuntimeFailure("pre-push stdin 第 %d 行 %s object id 非法" % (lineno, label))
        updates.append(PushUpdate(local_ref, local_sha, remote_ref, remote_sha))
    return updates


def is_zero_oid(value: str) -> bool:
    return len(value) in ZERO_LENGTHS and bool(value) and set(value) == {"0"}


def object_hash_length(root: Path) -> int:
    proc = run_git(root, ["rev-parse", "--show-object-format"], allow_failure=True)
    if proc.returncode == 0:
        value = text_of(proc.stdout).strip()
        if value == "sha256":
            return 64
        if value == "sha1":
            return 40
    proc = run_git(root, ["config", "--get", "extensions.objectformat"], allow_failure=True)
    value = text_of(proc.stdout).strip() if proc.returncode == 0 else ""
    if value == "sha256":
        return 64
    return 40


def is_zero_oid_for_length(value: str, length: int) -> bool:
    return len(value) == length and bool(value) and set(value) == {"0"}


def peel_to_commit(root: Path, oid: str) -> Optional[str]:
    proc = run_git(root, ["cat-file", "-t", oid], allow_failure=True)
    if proc.returncode != 0:
        raise RuntimeFailure("待推对象缺失或损坏：%s" % oid)
    objtype = text_of(proc.stdout).strip()
    if objtype == "commit":
        return oid
    if objtype == "tag":
        peeled = run_git(root, ["rev-parse", oid + "^{}"], allow_failure=True)
        if peeled.returncode != 0:
            raise RuntimeFailure("无法解析 annotated tag 目标：%s" % oid)
        target = text_of(peeled.stdout).strip().splitlines()[0]
        target_type = text_of(run_git(root, ["cat-file", "-t", target]).stdout).strip()
        if target_type == "commit":
            return target
        return None
    if objtype in ("blob", "tree"):
        return None
    raise RuntimeFailure("待推对象类型无法处理：%s 是 %s" % (oid, objtype))


def config_entries(root: Path, pattern: str) -> List[Tuple[str, str]]:
    proc = run_git(root, ["config", "--get-regexp", pattern], allow_failure=True)
    if proc.returncode != 0:
        return []
    entries = []
    for line in text_of(proc.stdout).splitlines():
        if not line.strip():
            continue
        key, _, value = line.partition(" ")
        entries.append((key, value.strip()))
    return entries


def normalize_url(url: str) -> str:
    value = url.strip()
    while value.endswith("/"):
        value = value[:-1]
    if value.endswith(".git"):
        value = value[:-4]
    # Normalize common scp-style SSH syntax to an ssh://-like comparable form.
    match = re.match(r"^([^/@:]+)@([^:]+):(.+)$", value)
    if match:
        value = "ssh://%s@%s/%s" % (match.group(1), match.group(2), match.group(3))
    return value


def urls_match(configured: str, actual: str) -> bool:
    if normalize_url(configured) == normalize_url(actual):
        return True
    # Local paths may differ syntactically but resolve to the same directory.
    if "://" not in configured and not re.match(r"^[^/@:]+@[^:]+:", configured):
        try:
            return os.path.realpath(configured) == os.path.realpath(actual)
        except Exception:
            return False
    return False


def resolve_remote(root: Path, remote_arg: str, url_arg: str) -> Tuple[Optional[str], bool]:
    proc = run_git(root, ["config", "--get", "remote.%s.url" % remote_arg], allow_failure=True)
    if proc.returncode == 0 and text_of(proc.stdout).strip():
        return remote_arg, False

    candidates = []
    entries = config_entries(root, r"^remote\..*\.(url|pushurl)$")
    for key, value in entries:
        match = re.match(r"^remote\.(.*)\.(url|pushurl)$", key)
        if not match:
            continue
        name = match.group(1)
        if urls_match(value, url_arg or remote_arg):
            if name not in candidates:
                candidates.append(name)
    if len(candidates) == 1:
        return candidates[0], False
    return None, True


def default_tracking_ref(remote_name: str, remote_ref: str) -> Optional[str]:
    prefix = "refs/heads/"
    if not remote_ref.startswith(prefix):
        return None
    branch = remote_ref[len(prefix):]
    if not branch:
        return None
    return "refs/remotes/%s/%s" % (remote_name, branch)


def remote_tracking_view_mismatch(root: Path, remote_name: Optional[str], updates: List[PushUpdate]) -> bool:
    if not remote_name:
        return False
    for update in updates:
        tracking = default_tracking_ref(remote_name, update.remote_ref)
        if tracking is None:
            continue
        proc = run_git(root, ["rev-parse", "--verify", tracking], allow_failure=True)
        tracking_sha = text_of(proc.stdout).strip() if proc.returncode == 0 else ""
        if is_zero_oid(update.remote_sha):
            if tracking_sha:
                return True
        elif not tracking_sha or tracking_sha.lower() != update.remote_sha.lower():
            return True
    return False


def collect_commit_tips(root: Path, updates: List[PushUpdate]) -> Tuple[List[str], List[str], List[str]]:
    tips = []
    event_tips = []
    refs = []
    for update in updates:
        if is_zero_oid(update.local_sha):
            continue
        commit = peel_to_commit(root, update.local_sha)
        ref = update.remote_ref or update.local_ref
        if ref not in refs:
            refs.append(ref)
        if update.local_sha not in event_tips:
            event_tips.append(update.local_sha)
        if commit is not None and commit not in tips:
            tips.append(commit)
    return tips, refs, event_tips


def scan_authors(root: Path, tips: List[str], remote_name: Optional[str]) -> Counter:
    if not tips:
        return Counter()
    args = ["log", "--format=%an <%ae>"] + tips
    negative_oids = []
    if remote_name:
        refs_output = git_text(root, ["for-each-ref", "--format=%(objectname)", "refs/remotes/%s/" % remote_name])
        negative_oids = [line.strip() for line in refs_output.splitlines() if line.strip()]
    if negative_oids:
        args += ["--not"] + negative_oids
    output = git_text(root, args)
    return Counter(line for line in output.splitlines() if line.strip())


def get_current_identity(root: Path) -> Optional[str]:
    values = []
    for key in ("user.name", "user.email"):
        proc = run_git(root, ["config", "--get", key], allow_failure=True)
        value = text_of(proc.stdout).strip()
        if proc.returncode != 0 or not value:
            return None
        values.append(value)
    return "%s <%s>" % (values[0], values[1])


def reflog_entries(logfile: Path) -> List[Tuple[int, int, str]]:
    if not logfile.exists():
        return []
    entries = []
    try:
        lines = logfile.read_bytes().decode("utf-8", "surrogateescape").splitlines()
    except Exception:
        return []
    pattern = re.compile(r"^((?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64}))\s+((?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64}))\s+.*\s([0-9]{9,})\s+[+-][0-9]{4}$")
    for index, line in enumerate(lines):
        if "\t" not in line:
            continue
        left, message = line.split("\t", 1)
        if message.strip() != "update by push":
            continue
        match = pattern.match(left.strip())
        if not match:
            continue
        newsha = match.group(2).lower()
        timestamp = int(match.group(3))
        entries.append((timestamp, index, newsha))
    return entries


def commit_author(root: Path, oid: str) -> Optional[str]:
    commit = peel_to_commit(root, oid)
    if commit is None:
        return None
    proc = run_git(root, ["log", "-1", "--format=%an <%ae>", commit], allow_failure=True)
    if proc.returncode != 0:
        return None
    value = text_of(proc.stdout).strip()
    return value or None


def compute_baseline(root: Path, common_dir: Path, remote_name: Optional[str]) -> Tuple[bool, Set[str]]:
    if not remote_name:
        return False, set()
    refs_output = git_text(root, ["for-each-ref", "--format=%(refname)", "refs/remotes/%s/" % remote_name])
    all_entries = []
    for ref in [line.strip() for line in refs_output.splitlines() if line.strip()]:
        logfile = common_dir / "logs" / ref
        for timestamp, index, newsha in reflog_entries(logfile):
            all_entries.append((timestamp, index, ref, newsha))
    if not all_entries:
        return False, set()

    by_timestamp = {}  # type: Dict[int, List[Tuple[int, str, str]]]
    for timestamp, index, ref, newsha in all_entries:
        by_timestamp.setdefault(timestamp, []).append((index, ref, newsha))

    for timestamp in sorted(by_timestamp.keys(), reverse=True):
        # If a ref has multiple entries in the same timestamp group, use the later file line.
        latest_by_ref = {}
        for index, ref, newsha in by_timestamp[timestamp]:
            if ref not in latest_by_ref or index > latest_by_ref[ref][0]:
                latest_by_ref[ref] = (index, newsha)
        authors = set()
        for _, newsha in latest_by_ref.values():
            if is_zero_oid(newsha):
                continue
            try:
                author = commit_author(root, newsha)
            except GuardError:
                author = None
            if author:
                authors.add(author)
        if authors:
            return True, authors
    return False, set()


def evaluate(root: Path, common_dir: Path, remote_arg: str, url_arg: str, input_text: str) -> ScanResult:
    updates = parse_push_updates(input_text)
    hash_length = object_hash_length(root)
    active_updates = [u for u in updates if not is_zero_oid_for_length(u.local_sha, hash_length)]
    if not active_updates:
        # deletion-only or empty input: exit before any config/structure checks.
        return ScanResult([], [], [], 0, Counter(), None, False, False, set(), [], [], None, Roster(), ToolConfig(mode="legacy"), [], [])

    config = load_config_file(root)
    roster, notices = load_roster_and_validate(root, config)
    notices.extend(validate_repo_local_config(root, config))

    remote_name, degraded_url_push = resolve_remote(root, remote_arg, url_arg)
    tips, refs, event_tips = collect_commit_tips(root, active_updates)
    stale_view = remote_tracking_view_mismatch(root, remote_name, active_updates)
    for update in active_updates:
        if is_zero_oid_for_length(update.remote_sha, hash_length):
            continue
        exists = run_git(root, ["cat-file", "-e", update.remote_sha], allow_failure=True)
        if exists.returncode != 0:
            stale_view = True
    authors = scan_authors(root, tips, remote_name)
    current_identity = get_current_identity(root)

    baseline_available, baseline_authors = compute_baseline(root, common_dir, remote_name)
    outside = []
    mismatch = []
    for author in sorted(authors.keys()):
        in_legal = True if config.policy == "allow_any" else (author == current_identity or roster.contains(author))
        if not in_legal:
            outside.append(author)
        if baseline_available and author not in baseline_authors:
            mismatch.append(author)

    scan_warnings = []
    if degraded_url_push:
        scan_warnings.append("push 目标无法映射到 configured remote；已降级为无 baseline + 全量扫描。")
    if stale_view:
        scan_warnings.append("本地 remote-tracking/远端旧值视图不完整；已按 stale view 降级为一次人为确认。")
    if not baseline_available:
        scan_warnings.append("提示：无可用 last-push baseline；仅执行名单门，baseline 门本次不可用。")

    all_input_refs = []
    for update in updates:
        ref = update.remote_ref or update.local_ref
        if ref and ref not in all_input_refs:
            all_input_refs.append(ref)

    return ScanResult(
        updates=active_updates,
        refs=all_input_refs or list(dict.fromkeys(refs)),
        tips=event_tips,
        commit_count=sum(authors.values()),
        authors=authors,
        remote_name=remote_name,
        degraded_url_push=degraded_url_push,
        baseline_available=baseline_available,
        baseline_authors=baseline_authors,
        outside_roster=outside,
        baseline_mismatch=mismatch,
        legal_identity=current_identity,
        roster=roster,
        config=config,
        notices=notices,
        scan_warnings=scan_warnings,
        degraded_stale_view=stale_view,
    )


def sanitize_reason(reason: str, identities: Iterable[str]) -> Tuple[str, bool]:
    sanitized = reason
    changed = False
    emails = set()
    names = set()
    for author in identities:
        email = extract_author_email(author)
        if email:
            emails.add(email)
        if author.endswith(">") and "<" in author:
            names.add(author.rsplit("<", 1)[0].strip())
        if author:
            before = sanitized
            sanitized = sanitized.replace(author, "[identity-redacted]")
            changed = changed or before != sanitized
    for email in sorted(emails, key=len, reverse=True):
        before = sanitized
        sanitized = sanitized.replace(email, "[email-redacted]")
        changed = changed or before != sanitized
    for name in sorted(names, key=len, reverse=True):
        if not name:
            continue
        before = sanitized
        sanitized = sanitized.replace(name, "[name-redacted]")
        changed = changed or before != sanitized

    def redact_email(match):
        nonlocal changed
        changed = True
        return "[email-redacted]"

    sanitized = EMAIL_TOKEN_RE.sub(redact_email, sanitized)

    def redact_path_or_url(match):
        nonlocal changed
        changed = True
        return "[path-or-url-redacted]"

    sanitized = PATH_OR_URL_TOKEN_RE.sub(redact_path_or_url, sanitized)
    return sanitized, changed


def make_event(result: ScanResult, mechanism: Mechanism, disposition: str, reason: str, reason_sanitized: bool, confirmation_source: str = "interactive-tty") -> dict:
    if confirmation_source not in ("interactive-tty", "agent-mediated", "test-env"):
        raise RuntimeFailure("未知 confirmation_source：%s" % confirmation_source)
    flagged = sorted(set(result.outside_roster) | set(result.baseline_mismatch))
    reason, resanitized = sanitize_reason(reason, flagged)
    reason_sanitized = bool(reason_sanitized or resanitized)
    commit_scope = {
        "new_commit_count": result.commit_count,
        "tips_included": disposition == "放行并留痕",
    }
    if disposition == "放行并留痕":
        commit_scope["tips"] = result.tips
    remote = {}
    if result.remote_name:
        remote["name"] = result.remote_name
    return {
        "schema": "author-drift-guard.confirmation-event",
        "version": 1,
        "mechanism": {"id": mechanism.identifier, "version": mechanism.version},
        "occurred_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "remote": remote,
        "refs": result.refs,
        "commit_scope": commit_scope,
        "finding_counts": {
            "outside_roster": len(result.outside_roster),
            "baseline_mismatch": len(result.baseline_mismatch),
        },
        "baseline_available": result.baseline_available,
        "disposition": disposition,
        "reason": reason,
        "reason_sanitized": reason_sanitized,
        "confirmation_source": confirmation_source,
    }


def emit_event(event: dict) -> None:
    print_err(EVENT_BEGIN)
    print_err(json.dumps(event, ensure_ascii=False, indent=2, sort_keys=False))
    print_err(EVENT_END)


def open_tty():
    for candidate in ("/dev/tty", "CON:"):
        try:
            return open(candidate, "r+", encoding="utf-8", errors="replace", buffering=1)
        except Exception:
            continue
    return None


def print_human_panel(result: ScanResult) -> None:
    print_err("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print_err("author-drift-guard：本次 push 需要人为确认")
    if result.outside_roster:
        print_err("名单门命中（不在当前 git config ∪ roster 的合法集合内）：")
        for author in result.outside_roster:
            print_err("  %s — %d 个提交" % (author, result.authors[author]))
    if result.baseline_mismatch:
        print_err("baseline 门命中（与本机上次有效 push tip 作者集合不一致）：")
        for author in result.baseline_mismatch:
            print_err("  %s — %d 个提交" % (author, result.authors[author]))
    if result.legal_identity:
        print_err("当前 git config 身份：%s" % result.legal_identity)
    else:
        print_err("当前 git config 未形成完整 user.name/user.email 身份。")
    if result.baseline_available:
        print_err("本机上次有效 push tip 作者集合：")
        for author in sorted(result.baseline_authors):
            print_err("  %s" % author)
    for warning in result.scan_warnings:
        print_err(warning)
    print_err("注意：以下是终端人工判断信息，不要原样复制进 decision_log；结构化事件会自动去身份化。")
    print_err("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")


def confirm_interactively(result: ScanResult) -> Tuple[str, str, bool]:
    tty = open_tty()
    if tty is None:
        raise RuntimeFailure("当前无 tty，无法进行人为确认；已按 fail-closed 阻断 push")
    print_human_panel(result)
    flagged = sorted(set(result.outside_roster) | set(result.baseline_mismatch))
    try:
        while True:
            tty.write("请选择处置：1=放行并留痕 2=加入 roster 后放行 3=统一改写后重推 4=本次不推：")
            choice = tty.readline().strip()
            if choice in DISPOSITIONS:
                break
            tty.write("请输入 1/2/3/4。\n")
        while True:
            tty.write("请输入非空理由（将写入去身份化 confirmation event）：")
            reason = tty.readline().strip()
            if reason:
                sanitized, changed = sanitize_reason(reason, flagged)
                return DISPOSITIONS[choice], sanitized, changed
            tty.write("理由不能为空。\n")
    finally:
        try:
            tty.close()
        except Exception:
            pass


def print_scan_json(result: ScanResult) -> None:
    payload = {
        "status": "confirmation-required" if (result.outside_roster or result.baseline_mismatch or ((result.degraded_url_push or result.degraded_stale_view) and result.commit_count)) else "clean",
        "mode": result.config.mode,
        "policy": result.config.policy,
        "remote": {"name": result.remote_name} if result.remote_name else {},
        "commit_count": result.commit_count,
        "refs": result.refs,
        "baseline_available": result.baseline_available,
        "finding_counts": {
            "outside_roster": len(result.outside_roster),
            "baseline_mismatch": len(result.baseline_mismatch),
        },
        "degraded_url_push": result.degraded_url_push,
        "degraded_stale_view": result.degraded_stale_view,
        "notices": result.notices + result.scan_warnings,
        "authors": [
            {
                "author": author,
                "commits": result.authors[author],
                "outside_roster": author in result.outside_roster,
                "baseline_mismatch": author in result.baseline_mismatch,
            }
            for author in sorted(result.authors)
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def read_stdin_text() -> str:
    data = sys.stdin.buffer.read()
    return data.decode("utf-8", "surrogateescape")


def evaluate_from_cli(args) -> ScanResult:
    root, common = discover_repo()
    return evaluate(root, common, args.remote or "", args.url or "", read_stdin_text())


def result_needs_confirmation(result: ScanResult) -> bool:
    return bool(result.outside_roster or result.baseline_mismatch or ((result.degraded_url_push or result.degraded_stale_view) and result.commit_count))


def command_scan(args) -> int:
    result = evaluate_from_cli(args)
    print_scan_json(result)
    if result_needs_confirmation(result):
        return 2
    return 0


def command_confirm(args) -> int:
    if args.disposition not in DISPOSITIONS.values():
        print_err("disposition 必须是四条闭集之一")
        return 64
    if not args.reason.strip():
        print_err("reason 必须非空")
        return 64

    result = evaluate_from_cli(args)
    if not result.updates:
        print_err("deletion-only/空输入不产生 confirmation event")
        return 2
    if result.config.policy == "require_unify" and result.outside_roster:
        print_err("require_unify 政策硬阻断不是人为确认路径，不输出 confirmation event")
        return 2
    if not result_needs_confirmation(result):
        print_err("扫描结果为 clean，无 confirmation event 可生成")
        return 2

    flagged = sorted(set(result.outside_roster) | set(result.baseline_mismatch))
    reason, changed = sanitize_reason(args.reason.strip(), flagged)
    if not reason.strip():
        print_err("reason 脱敏后为空；请改写理由")
        return 64
    mechanism = load_mechanism()
    event = make_event(result, mechanism, args.disposition, reason, changed, confirmation_source="agent-mediated")
    emit_event(event)
    return 0


def command_check(args) -> int:
    result = evaluate_from_cli(args)
    if not result.updates:
        return 0

    for notice in result.notices:
        print_err(notice)

    if result.config.policy == "require_unify" and result.outside_roster:
        print_err("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print_err("author-drift-guard：require_unify 政策硬阻断")
        print_err("以下作者不在当前 git config ∪ roster 合法集合内：")
        for author in result.outside_roster:
            print_err("  %s — %d 个提交" % (author, result.authors[author]))
        print_err("该政策硬阻断不是人为确认路径，不输出 confirmation event。")
        print_err("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        return 1

    needs_confirmation = result_needs_confirmation(result)
    if not needs_confirmation:
        for warning in result.scan_warnings:
            print_err(warning)
        return 0

    mechanism = load_mechanism()
    disposition, reason, reason_sanitized = confirm_interactively(result)
    event = make_event(result, mechanism, disposition, reason, reason_sanitized)
    emit_event(event)
    if disposition in BLOCKING_DISPOSITIONS:
        print_err("已选择 `%s`；本次 push 已阻断。完成对应处置后请重新 push。" % disposition)
        return 1
    return 0


def print_version() -> int:
    mechanism = load_mechanism()
    print("%s %s" % (mechanism.identifier, mechanism.version))
    return 0


def usage() -> str:
    return "usage: author_drift_guard.py --version | check <remote> <url> | scan <remote> <url> | confirm <remote> <url> <disposition> <reason>"


def main(argv: Sequence[str]) -> int:
    configure_stdio()
    if len(argv) >= 2 and argv[1] == "--version":
        return print_version()
    if len(argv) < 2 or argv[1] not in ("check", "scan", "confirm"):
        print_err(usage())
        return 64
    if argv[1] == "confirm" and len(argv) != 6:
        print_err(usage())
        return 64

    class Args:
        pass

    args = Args()
    args.command = argv[1]
    args.remote = argv[2] if len(argv) > 2 else ""
    args.url = argv[3] if len(argv) > 3 else ""
    if args.command == "confirm":
        args.disposition = argv[4]
        args.reason = argv[5]
    try:
        if args.command == "scan":
            return command_scan(args)
        if args.command == "confirm":
            return command_confirm(args)
        return command_check(args)
    except StructuralError as exc:
        print_err("author-drift-guard 结构硬错误：%s" % exc.message)
        return 1
    except RuntimeFailure as exc:
        print_err("author-drift-guard fail-closed：%s" % exc.message)
        return 1
    except GuardError as exc:
        print_err("author-drift-guard 错误：%s" % exc.message)
        return 1
    except Exception as exc:
        print_err("author-drift-guard 内部错误，fail-closed：%s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
