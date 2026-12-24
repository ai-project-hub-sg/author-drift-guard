#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Git-tracked Markdown lifecycle and link checker.

The module is intentionally standard-library only so it can run in CI and in
minimal local Python installations.  It has two explicit modes:

* steady: repository invariants checked by the ordinary unittest suite;
* freeze: an explicitly invoked changeset gate for frozen/versioned files.
"""

import argparse
import fnmatch
import json
import posixpath
import re
import subprocess
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

CONFIG_PATH = "governance/document-lifecycle.json"
LIFECYCLE_CLASSES = ("live", "frozen_evidence", "versioned_artifacts")
LINK_RE = re.compile(r"\[[^\]]*\]\((<[^<>]+>|[^\s)]+)(?:\s+[^)]*)?\)")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
DRIVE_RE = re.compile(r"^[A-Za-z]:")


class ConfigError(Exception):
    """Invalid lifecycle classification configuration."""


class GitRuntimeError(Exception):
    """Git output is unavailable or untrustworthy."""


@dataclass(frozen=True)
class LifecycleConfig:
    live: Tuple[str, ...]
    frozen_evidence: Tuple[str, ...]
    versioned_artifacts: Tuple[str, ...]

    def patterns(self, class_name: str) -> Tuple[str, ...]:
        return getattr(self, class_name)


@dataclass(frozen=True)
class ChangedFile:
    status: str
    path: str
    old_path: Optional[str] = None


@dataclass
class CheckResult:
    issues: List[str] = field(default_factory=list)
    skipped: bool = False
    skip_reason: str = ""
    detail: str = ""


def format_issue(path: str, line: Optional[int], message: str) -> str:
    if line is None:
        return "%s: %s" % (path, message)
    return "%s:%d: %s" % (path, line, message)


def _no_duplicate_object_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ConfigError("duplicate field %r in %s" % (key, CONFIG_PATH))
        obj[key] = value
    return obj


def parse_lifecycle_config_bytes(data: bytes, source: str = CONFIG_PATH) -> LifecycleConfig:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError("%s is not valid UTF-8: %s" % (source, exc))
    try:
        obj = json.loads(text, object_pairs_hook=_no_duplicate_object_pairs)
    except ConfigError:
        raise
    except (TypeError, ValueError) as exc:
        raise ConfigError("%s is not valid JSON: %s" % (source, exc))

    if not isinstance(obj, dict):
        raise ConfigError("%s must contain a single JSON object" % source)
    required = {"version", "live", "frozen_evidence", "versioned_artifacts"}
    unknown = sorted(set(obj) - required)
    missing = sorted(required - set(obj))
    if unknown:
        raise ConfigError("%s has unknown field(s): %s" % (source, ", ".join(unknown)))
    if missing:
        raise ConfigError("%s is missing field(s): %s" % (source, ", ".join(missing)))
    if type(obj["version"]) is not int or obj["version"] != 1:
        raise ConfigError("%s field 'version' must be the number 1" % source)

    values = {}
    for class_name in LIFECYCLE_CLASSES:
        raw = obj[class_name]
        if not isinstance(raw, list):
            raise ConfigError("%s field %r must be an array" % (source, class_name))
        patterns = []
        for index, pattern in enumerate(raw):
            label = "%s[%d]" % (class_name, index)
            if not isinstance(pattern, str) or not pattern.strip():
                raise ConfigError("%s has an empty glob at %s" % (source, label))
            if pattern != pattern.strip():
                raise ConfigError("%s glob at %s has leading/trailing whitespace" % (source, label))
            if pattern.startswith("/") or pattern.startswith("//") or DRIVE_RE.match(pattern):
                raise ConfigError("%s glob at %s must be repository-relative POSIX: %r" % (source, label, pattern))
            if "\\" in pattern:
                raise ConfigError("%s glob at %s must use POSIX '/' separators: %r" % (source, label, pattern))
            if not pattern.endswith(".md"):
                raise ConfigError("%s glob at %s does not select Markdown files: %r" % (source, label, pattern))
            patterns.append(pattern)
        values[class_name] = tuple(patterns)
    return LifecycleConfig(**values)


def _git_bytes(repo: Path, args: Sequence[str], error_label: str) -> bytes:
    proc = subprocess.run(
        ["git"] + [str(arg) for arg in args],
        cwd=str(repo),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", "replace").strip()
        raise GitRuntimeError("%s failed: %s" % (error_label, stderr or "exit code %d" % proc.returncode))
    return proc.stdout


def _decode_nul_paths(raw: bytes, error_label: str) -> List[str]:
    if not raw:
        return []
    parts = raw.split(b"\0")
    if parts and parts[-1] == b"":
        parts = parts[:-1]
    paths = []
    for part in parts:
        try:
            path = part.decode("utf-8")
        except UnicodeDecodeError:
            raise GitRuntimeError("%s returned a non-UTF-8 path; refusing to guess" % error_label)
        if path:
            paths.append(path)
    return paths


def git_tracked_paths(repo: Path, revision: Optional[str] = None) -> List[str]:
    if revision is None:
        raw = _git_bytes(repo, ["ls-files", "-z"], "git ls-files")
        return _decode_nul_paths(raw, "git ls-files")
    raw = _git_bytes(repo, ["ls-tree", "-r", "-z", "--name-only", revision], "git ls-tree")
    return _decode_nul_paths(raw, "git ls-tree")


def git_file_bytes(repo: Path, path: str, revision: str) -> bytes:
    return _git_bytes(repo, ["show", "%s:%s" % (revision, path)], "git show %s" % path)


def load_lifecycle_config(repo: Path, revision: Optional[str] = None) -> LifecycleConfig:
    if revision is None:
        path = repo / CONFIG_PATH
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise ConfigError("%s is missing or unreadable: %s" % (CONFIG_PATH, exc))
    else:
        try:
            data = git_file_bytes(repo, CONFIG_PATH, revision)
        except GitRuntimeError as exc:
            raise ConfigError("%s is missing or unreadable at %s: %s" % (CONFIG_PATH, revision, exc))
    return parse_lifecycle_config_bytes(data)


def _match_glob(pattern: str, path: str) -> bool:
    pattern_parts = tuple(pattern.split("/"))
    path_parts = tuple(path.split("/"))

    @lru_cache(maxsize=None)
    def rec(pattern_index: int, path_index: int) -> bool:
        if pattern_index == len(pattern_parts):
            return path_index == len(path_parts)
        token = pattern_parts[pattern_index]
        if token == "**":
            for consumed in range(path_index, len(path_parts) + 1):
                if rec(pattern_index + 1, consumed):
                    return True
            return False
        if path_index >= len(path_parts):
            return False
        return fnmatch.fnmatchcase(path_parts[path_index], token) and rec(pattern_index + 1, path_index + 1)

    return rec(0, 0)


def lifecycle_hits(config: LifecycleConfig, path: str) -> List[str]:
    hits = []
    for class_name in LIFECYCLE_CLASSES:
        if any(_match_glob(pattern, path) for pattern in config.patterns(class_name)):
            hits.append(class_name)
    return hits


def classify_markdown_paths(config: LifecycleConfig, paths: Iterable[str]) -> Tuple[Dict[str, str], List[str]]:
    classification = {}
    issues = []
    for path in paths:
        hits = lifecycle_hits(config, path)
        if len(hits) == 1:
            classification[path] = hits[0]
        elif not hits:
            issues.append(format_issue(path, None, "Markdown file is not classified in %s" % CONFIG_PATH))
        else:
            issues.append(
                format_issue(path, None, "Markdown file matches overlapping lifecycle classes: %s" % ", ".join(hits))
            )
    return classification, issues


def fence_line_states(lines: Sequence[str]) -> Tuple[List[bool], bool]:
    """Return zero-based outside-fence flags plus whether all fences close."""
    outside = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in lines:
        match = FENCE_RE.match(line)
        if match:
            marker = match.group(1)
            char = marker[0]
            length = len(marker)
            if not in_fence:
                in_fence = True
                fence_char = char
                fence_len = length
                outside.append(False)
                continue
            if char == fence_char and length >= fence_len:
                in_fence = False
                outside.append(False)
                continue
        outside.append(not in_fence)
    return outside, not in_fence


def load_markdown_lines(repo: Path, path: str, revision: Optional[str] = None):
    if revision is None:
        try:
            data = (repo / path).read_bytes()
        except OSError as exc:
            raise GitRuntimeError("%s is tracked but unreadable in the worktree: %s" % (path, exc))
    else:
        data = git_file_bytes(repo, path, revision)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError("%s is not valid UTF-8: %s" % (path, exc))
    if "\x00" in text:
        raise ConfigError("%s contains NUL bytes and is not safe Markdown text" % path)
    text = text.replace("\r\n", "\n")
    lines = text.split("\n")
    outside, balanced = fence_line_states(lines)
    return lines, outside, balanced


def normalize_link_target(source_path: str, raw_target: str):
    """Return (action, target-or-error). action is skip, ok, or error."""
    target = raw_target.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1]
    if not target:
        return "ok", source_path
    if target.startswith("#"):
        return "skip", ""
    lower = target.lower()
    if lower.startswith(("http://", "https://", "mailto:")):
        return "skip", ""
    if DRIVE_RE.match(target):
        return "error", "drive-letter path is not portable: %r" % raw_target
    if SCHEME_RE.match(target):
        return "skip", ""
    if target.startswith("//") or target.startswith("\\\\"):
        return "error", "UNC or network path is not portable: %r" % raw_target
    if target.startswith("/") or target.startswith("\\"):
        return "error", "absolute path is not allowed: %r" % raw_target
    if "\\" in target:
        return "error", "backslash path separators are not portable; use '/': %r" % raw_target

    target_without_fragment = target.split("#", 1)[0]
    if not target_without_fragment:
        return "ok", source_path
    base_dir = posixpath.dirname(source_path)
    resolved = posixpath.normpath(posixpath.join(base_dir, target_without_fragment))
    if resolved == ".." or resolved.startswith("../"):
        return "error", "path escapes the repository root: %r" % raw_target
    if posixpath.isabs(resolved):
        return "error", "absolute path is not allowed: %r" % raw_target
    return "ok", resolved


def tracked_target_exists(target: str, tracked_paths: Set[str]) -> bool:
    if target in tracked_paths:
        return True
    if target == ".":
        return bool(tracked_paths)
    prefix = target.rstrip("/") + "/"
    return any(path.startswith(prefix) for path in tracked_paths)


def scan_link_lines(
    source_path: str,
    lines: Sequence[str],
    outside: Sequence[bool],
    line_numbers: Iterable[int],
    tracked_paths: Set[str],
) -> List[str]:
    issues = []
    for line_number in sorted(set(line_numbers)):
        if line_number < 1 or line_number > len(lines):
            issues.append(format_issue(source_path, line_number, "diff line is outside the postimage file"))
            continue
        if not outside[line_number - 1]:
            continue
        line = lines[line_number - 1]
        for match in LINK_RE.finditer(line):
            raw_target = match.group(1)
            action, value = normalize_link_target(source_path, raw_target)
            if action == "skip":
                continue
            if action == "error":
                issues.append(format_issue(source_path, line_number, value))
                continue
            if not tracked_target_exists(value, tracked_paths):
                issues.append(
                    format_issue(source_path, line_number, "missing git-tracked target %r for link %r" % (value, raw_target))
                )
    return issues


def markdown_static_issues(path: str, balanced: bool) -> List[str]:
    if balanced:
        return []
    return [format_issue(path, None, "unbalanced fenced code block")]


def check_steady(repo: Path) -> CheckResult:
    try:
        tracked_list = git_tracked_paths(repo)
    except GitRuntimeError as exc:
        return CheckResult(issues=["steady check failed closed: %s" % exc])
    try:
        config = load_lifecycle_config(repo)
    except ConfigError as exc:
        return CheckResult(issues=["steady check failed closed: %s" % exc])

    tracked_set = set(tracked_list)
    markdown_paths = [path for path in tracked_list if path.endswith(".md")]
    classification, issues = classify_markdown_paths(config, markdown_paths)
    if issues:
        return CheckResult(issues=["steady check failed closed: %s" % issue for issue in issues])

    for path in markdown_paths:
        try:
            lines, outside, balanced = load_markdown_lines(repo, path)
        except (ConfigError, GitRuntimeError) as exc:
            issues.append("steady check failed closed: %s" % exc)
            continue
        issues.extend(markdown_static_issues(path, balanced))
        if classification.get(path) == "live":
            issues.extend(scan_link_lines(path, lines, outside, range(1, len(lines) + 1), tracked_set))
    return CheckResult(
        issues=issues,
        detail="checked %d git-tracked Markdown files (%d live)" % (
            len(markdown_paths),
            sum(1 for path in markdown_paths if classification.get(path) == "live"),
        ),
    )


def verify_commit(repo: Path, revision: str) -> str:
    if not revision or not revision.strip():
        raise GitRuntimeError("freeze-time baseline is missing or empty")
    revision = revision.strip()
    raw = _git_bytes(repo, ["rev-parse", "--verify", "%s^{commit}" % revision], "git rev-parse baseline")
    return raw.decode("ascii", "replace").strip()


def verify_single_merge_base(repo: Path, base_revision: str) -> str:
    proc = subprocess.run(
        ["git", "merge-base", "--all", base_revision, "HEAD"],
        cwd=str(repo),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if proc.returncode not in (0, 1):
        stderr = proc.stderr.decode("utf-8", "replace").strip()
        raise GitRuntimeError("git merge-base failed: %s" % (stderr or "exit code %d" % proc.returncode))
    candidates = [line.strip() for line in proc.stdout.decode("ascii", "replace").splitlines() if line.strip()]
    if proc.returncode == 1 or not candidates:
        raise GitRuntimeError("no merge base exists between baseline and HEAD")
    if len(candidates) != 1:
        raise GitRuntimeError("multiple merge bases make the freeze-time diff ambiguous")
    return candidates[0]


def _decode_single_diff_path(raw: bytes) -> str:
    try:
        path = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise GitRuntimeError("git diff --name-status returned a non-UTF-8 path; refusing to guess")
    if not path:
        raise GitRuntimeError("git diff --name-status returned an empty path")
    return path


def parse_name_status_z(raw: bytes) -> List[ChangedFile]:
    parts = raw.split(b"\0")
    if parts and parts[-1] == b"":
        parts = parts[:-1]
    changed = []
    index = 0
    while index < len(parts):
        try:
            status = parts[index].decode("ascii")
        except UnicodeDecodeError:
            raise GitRuntimeError("git diff --name-status returned a non-ASCII status")
        index += 1
        if not status:
            raise GitRuntimeError("git diff --name-status returned an empty status")
        code = status[0]
        if code in ("R", "C"):
            if index + 1 >= len(parts):
                raise GitRuntimeError("git diff --name-status rename/copy entry is truncated")
            old_path = _decode_single_diff_path(parts[index])
            new_path = _decode_single_diff_path(parts[index + 1])
            index += 2
            changed.append(ChangedFile(status=status, path=new_path, old_path=old_path))
        elif code in ("A", "M", "T"):
            if index >= len(parts):
                raise GitRuntimeError("git diff --name-status entry is truncated")
            path = _decode_single_diff_path(parts[index])
            index += 1
            changed.append(ChangedFile(status=status, path=path))
        else:
            raise GitRuntimeError("git diff --name-status returned unexpected status %r" % status)
    return changed


def diff_added_postimage_lines(repo: Path, base_revision: str, path: str) -> List[int]:
    raw = _git_bytes(
        repo,
        ["diff", "--unified=0", "--no-ext-diff", "--no-color", "%s..HEAD" % base_revision, "--", ":(literal)" + path],
        "git diff postimage lines for %s" % path,
    )
    text = raw.decode("utf-8", "replace")
    added = []
    in_hunk = False
    new_line = None
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
    saw_hunk = False
    for line in text.splitlines():
        match = hunk_re.match(line)
        if match:
            saw_hunk = True
            in_hunk = True
            new_line = int(match.group(1))
            continue
        if not in_hunk or new_line is None:
            continue
        if line.startswith("+"):
            added.append(new_line)
            new_line += 1
        elif line.startswith("-"):
            continue
        elif line.startswith("\\"):
            continue
        else:
            new_line += 1
    if not saw_hunk:
        if "Binary files" in text:
            raise GitRuntimeError("git diff reports %s as binary; cannot determine postimage lines" % path)
        return []
    return added


def changed_markdown_issues(repo: Path, base_revision: str, changed: ChangedFile, config: LifecycleConfig, tracked_set: Set[str]) -> List[str]:
    path = changed.path
    if not path.endswith(".md"):
        return []
    hits = lifecycle_hits(config, path)
    if len(hits) != 1:
        if not hits:
            return ["freeze check failed closed: %s" % format_issue(path, None, "Markdown file is not classified in %s" % CONFIG_PATH)]
        return [
            "freeze check failed closed: %s"
            % format_issue(path, None, "Markdown file matches overlapping lifecycle classes: %s" % ", ".join(hits))
        ]
    if hits[0] == "live":
        return []

    try:
        lines, outside, balanced = load_markdown_lines(repo, path, "HEAD")
    except (ConfigError, GitRuntimeError) as exc:
        return ["freeze check failed closed: %s" % exc]
    issues = markdown_static_issues(path, balanced)
    if issues:
        return ["freeze check failed closed: %s" % issue for issue in issues]

    status_code = changed.status[0]
    if status_code in ("A", "C", "R"):
        line_numbers = range(1, len(lines) + 1)
    elif status_code == "M":
        try:
            line_numbers = diff_added_postimage_lines(repo, base_revision, path)
        except GitRuntimeError as exc:
            return ["freeze check failed closed: %s" % exc]
    else:
        return ["freeze check failed closed: unsupported status %r for %s" % (changed.status, path)]
    return scan_link_lines(path, lines, outside, line_numbers, tracked_set)


def check_freeze(repo: Path, base_revision: Optional[str], initial_commit: bool = False) -> CheckResult:
    if initial_commit:
        return CheckResult(
            skipped=True,
            skip_reason="caller explicitly declared that no conceptual changeset baseline exists (initial commit)",
            detail="freeze-time link check skipped",
        )
    if base_revision is None or not base_revision.strip():
        return CheckResult(issues=["freeze check failed closed: baseline revision is missing or empty"])

    try:
        base_sha = verify_commit(repo, base_revision)
        merge_base = verify_single_merge_base(repo, base_sha)
        config = load_lifecycle_config(repo, "HEAD")
        tracked_list = git_tracked_paths(repo, "HEAD")
        raw_changes = _git_bytes(
            repo,
            ["diff", "--name-status", "-z", "--diff-filter=ACMRT", "%s..HEAD" % merge_base],
            "git diff --name-status",
        )
        changed_files = parse_name_status_z(raw_changes)
    except (ConfigError, GitRuntimeError) as exc:
        return CheckResult(issues=["freeze check failed closed: %s" % exc])

    tracked_set = set(tracked_list)
    issues = []
    checked = 0
    for changed in changed_files:
        file_issues = changed_markdown_issues(repo, merge_base, changed, config, tracked_set)
        if changed.path.endswith(".md"):
            hits = lifecycle_hits(config, changed.path)
            if len(hits) == 1 and hits[0] != "live":
                checked += 1
        issues.extend(file_issues)
    return CheckResult(
        issues=issues,
        detail="checked %d frozen/versioned Markdown file(s) in %s...HEAD" % (checked, base_sha),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check git-tracked Markdown lifecycle invariants and links.")
    parser.add_argument("--repo", default=".", help="repository root (default: current directory)")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    subparsers.add_parser("steady", help="run the ordinary steady-state repository checks")

    freeze = subparsers.add_parser("freeze", help="run the explicitly enabled freeze-time changeset gate")
    freeze.add_argument("--base", help="baseline commit-ish for a three-dot diff against HEAD")
    freeze.add_argument(
        "--initial-commit",
        action="store_true",
        help="explicitly declare that no conceptual baseline exists and skip with a visible reason",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()

    if args.mode == "freeze" and args.initial_commit and args.base:
        print("freeze check invocation error: --base and --initial-commit are mutually exclusive", file=sys.stderr)
        return 2
    if args.mode == "freeze" and not args.initial_commit and args.base is None:
        print("freeze check invocation error: pass --base or explicitly pass --initial-commit", file=sys.stderr)
        return 2

    if args.mode == "steady":
        result = check_steady(repo)
        label = "steady-state"
    else:
        result = check_freeze(repo, args.base, args.initial_commit)
        label = "freeze-time"

    if result.issues:
        print("markdown lifecycle %s check FAILED" % label, file=sys.stderr)
        for issue in result.issues:
            print(issue, file=sys.stderr)
        return 1
    if result.skipped:
        print("markdown lifecycle %s check SKIPPED: %s" % (label, result.skip_reason))
    else:
        print("markdown lifecycle %s check passed: %s" % (label, result.detail or "no issues"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
