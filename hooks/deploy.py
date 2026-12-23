#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""author-drift-guard deployment engine (CR-0002 Slice D).

Single implementation of hook-side install / update / uninstall / status,
delegated to by both install.sh and install.ps1 so that the core safety
semantics are identical on every platform (C2-D5).

Layout installed into a consumer repository:

    <git-dir>/hooks/pre-push                            dispatcher (owned, marked)
    <git-dir>/hooks/pre-push.d/10-author-drift-guard    chain entry forwarder
    <git-dir>/hooks/pre-push.d/99-existing              migrated third-party hook (optional)
    <git-dir>/hooks/author-drift-guard/                 versioned payload directory
        pre-push                                        entry shim
        author_drift_guard.py                           python core
        mechanism.json                                  mechanism descriptor
        manifest.json                                   install manifest

Only Python standard library modules are used. This file never touches the
skill mounts; those remain the responsibility of the platform installers.
"""

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MANIFEST_TYPE = "author-drift-guard.install-manifest"
MANIFEST_VERSION = 1
TOOL_ID = "author-drift-guard"
PAYLOAD_DIRNAME = "author-drift-guard"
CHAIN_DIRNAME = "pre-push.d"
CHAIN_ENTRY_NAME = "10-author-drift-guard"
MIGRATED_NAME = "99-existing"
DISPATCHER_MARK = "author-drift-guard:dispatcher:v1"
CHAIN_MARK = "author-drift-guard:chain-entry:v1"
LEGACY_SHIM_MARK = "author-drift-guard :: thin pre-push shim"
STRATEGY_MARK_PREFIX = "author-drift-guard:dispatcher-strategy:"

# payload 内文件:源相对路径(相对 source root) -> payload 内名字
PAYLOAD_FILES = {
    "hooks/pre-push": "pre-push",
    "hooks/author_drift_guard.py": "author_drift_guard.py",
    "mechanism.json": "mechanism.json",
}
SHELL_PAYLOAD_NAMES = {"pre-push"}
ENTRY_TEMPLATE_FILES = {
    "dispatcher": "hooks/dispatcher",
    "chain_entry": "hooks/chain-entry",
}
# manifest 顶层字段闭集(C2-D3)
MANIFEST_KEYS = {
    "manifest_type",
    "manifest_version",
    "tool",
    "version",
    "installed_at",
    "source",
    "payload_files",
    "entry",
    "migrated_hooks",
}


class DeployError(Exception):
    """User-facing deployment failure; message printed to stderr, exit 1."""


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def normalize_lf(data):
    """CRLF -> LF;孤立的 CR 原样保留(shell 文件校验阶段会拒绝残余 CR)。"""
    return data.replace(b"\r\n", b"\n")


def read_bytes(path):
    return Path(path).read_bytes()


def write_temp_in(dirpath, data, prefix, executable=False):
    """在目标目录内写临时文件,返回路径;调用方负责 os.replace 或清理。"""
    fd, tmpname = tempfile.mkstemp(prefix=prefix, dir=str(dirpath))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
    except BaseException:
        os.unlink(tmpname)
        raise
    if executable:
        try:
            os.chmod(tmpname, 0o755)
        except OSError:
            pass
    return tmpname


def atomic_write(path, data, executable=False):
    """同一目录内先写临时文件再 os.replace,避免半截文件。"""
    path = Path(path)
    tmpname = write_temp_in(path.parent, data, path.name + ".tmp-", executable=executable)
    try:
        os.replace(tmpname, str(path))
    except BaseException:
        try:
            os.unlink(tmpname)
        except OSError:
            pass
        raise


def backup_name(path, dest_dir=None):
    stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    if dest_dir is not None:
        base = "%s.author-drift-guard-backup-%s" % (os.path.basename(str(path)), stamp)
        candidate = os.path.join(str(dest_dir), base)
    else:
        candidate = "%s.author-drift-guard-backup-%s" % (path, stamp)
    i = 0
    while os.path.lexists(candidate):
        i += 1
        if dest_dir is not None:
            base = "%s.author-drift-guard-backup-%s-%s" % (os.path.basename(str(path)), stamp, i)
            candidate = os.path.join(str(dest_dir), base)
        else:
            candidate = "%s.author-drift-guard-backup-%s-%s" % (path, stamp, i)
    return candidate


def move_to_backup(path, dest_dir=None):
    """移动到备份。dest_dir 用于 payload 内文件:目录本身将被删除时,
    备份必须落到目录外(hooks 根目录),否则目录永远清不空。"""
    backup = backup_name(str(path), dest_dir=dest_dir)
    shutil.move(str(path), backup)
    print("backup: %s -> %s" % (path, backup))
    return backup


def copy_to_backup(path):
    """复制而非移动(迁移第三方 hook 时用,原件随后才移入链目录)。"""
    backup = backup_name(str(path))
    shutil.copy2(str(path), backup)
    print("backup: %s -> %s (copy)" % (path, backup))
    return backup


def lexists(path):
    return os.path.lexists(str(path))


def is_dir_no_link(path):
    return os.path.isdir(str(path)) and not os.path.islink(str(path))


def run_git_quiet(args):
    try:
        return subprocess.run(["git"] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError:
        raise DeployError("找不到 git 可执行文件;请先安装 git")


def resolve_hooks_dir(repo):
    proc = run_git_quiet(["-C", str(repo), "rev-parse", "--git-path", "hooks"])
    if proc.returncode != 0:
        raise DeployError("无法解析 git hooks 路径: %s" % repo)
    text = proc.stdout.decode("utf-8", "replace").strip()
    if not text:
        raise DeployError("无法解析 git hooks 路径: %s" % repo)
    if os.path.isabs(text):
        return Path(text)
    if len(text) >= 3 and text[1] == ":" and text[0].isalpha():
        # Windows 驱动器绝对路径(os.path.isabs 在 posix 形态下不认)
        return Path(text)
    msys = _msys_to_nt(text)
    if msys and os.path.isdir(os.path.dirname(msys) or "."):
        return Path(msys)
    return Path(repo) / text


def _msys_to_nt(text):
    """/e/foo -> E:/foo;仅当父目录真实存在时才采用,避免把 /tmp 之类误判成 T 盘。"""
    if len(text) >= 3 and text[0] == "/" and text[1].isalpha() and text[2] == "/":
        return text[1].upper() + ":" + text[2:]
    return None


def ensure_git_repo(repo):
    proc = run_git_quiet(["-C", str(repo), "rev-parse", "--is-inside-work-tree"])
    if proc.returncode != 0:
        raise DeployError("不是 git 仓库: %s" % repo)


def source_root_default():
    return Path(__file__).resolve().parents[1]


def load_source_payload(source_root):
    """读取源 payload/entry 模板,LF 规范化,校验 shell 文件无残余 CR、有 shebang。"""
    source_root = Path(source_root)
    files = {}
    for rel, name in sorted(PAYLOAD_FILES.items()):
        path = source_root / rel
        if not path.is_file():
            raise DeployError("源 payload 缺失: %s" % path)
        data = normalize_lf(read_bytes(path))
        if name in SHELL_PAYLOAD_NAMES:
            if b"\r" in data:
                raise DeployError("源文件含孤立 CR,无法安全安装: %s" % path)
            if not data.startswith(b"#!"):
                raise DeployError("源 hook 缺少 shebang: %s" % path)
        files[name] = data
    entries = {}
    for key, rel in sorted(ENTRY_TEMPLATE_FILES.items()):
        path = source_root / rel
        if not path.is_file():
            raise DeployError("源 entry 模板缺失: %s" % path)
        data = normalize_lf(read_bytes(path))
        if b"\r" in data:
            raise DeployError("源文件含孤立 CR,无法安全安装: %s" % path)
        if not data.startswith(b"#!"):
            raise DeployError("源 entry 模板缺少 shebang: %s" % path)
        entries[key] = data
    try:
        mechanism = json.loads(files["mechanism.json"].decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise DeployError("mechanism.json 不可解析")
    version = mechanism.get("version")
    if not isinstance(version, str) or not version:
        raise DeployError("mechanism.json 缺少有效 version")
    commit = None
    try:
        proc = subprocess.run(
            ["git", "-C", str(source_root), "rev-parse", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError:
        proc = None
    if proc is not None and proc.returncode == 0:
        commit = proc.stdout.decode("ascii", "replace").strip() or None
    return {
        "files": files,
        "entries": entries,
        "version": version,
        "commit": commit,
    }


def build_manifest(source, migrated_hooks):
    return {
        "manifest_type": MANIFEST_TYPE,
        "manifest_version": MANIFEST_VERSION,
        "tool": TOOL_ID,
        "version": source["version"],
        "installed_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {"version": source["version"], "commit": source["commit"]},
        "payload_files": {name: sha256_bytes(data) for name, data in sorted(source["files"].items())},
        "entry": {
            "dispatcher_sha256": sha256_bytes(source["entries"]["dispatcher"]),
            "chain_entry_sha256": sha256_bytes(source["entries"]["chain_entry"]),
            "dispatcher_strategy": dispatcher_strategy(source["entries"]["dispatcher"]),
        },
        "migrated_hooks": migrated_hooks,
    }


def manifest_bytes(manifest):
    return (json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def dispatcher_strategy(dispatcher_data):
    for line in dispatcher_data.decode("utf-8", "replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("#") and STRATEGY_MARK_PREFIX in stripped:
            return stripped.split(STRATEGY_MARK_PREFIX, 1)[1].strip()
    return "unknown"


def validate_manifest(data):
    if not isinstance(data, dict):
        return None
    if data.get("manifest_type") != MANIFEST_TYPE:
        return None
    if data.get("manifest_version") != MANIFEST_VERSION:
        return None
    if data.get("tool") != TOOL_ID:
        return None
    if not isinstance(data.get("payload_files"), dict):
        return None
    if not isinstance(data.get("entry"), dict):
        return None
    if not isinstance(data.get("migrated_hooks"), list):
        return None
    if not set(data.keys()) <= MANIFEST_KEYS:
        return None
    return data


def load_manifest(payload_dir):
    path = Path(payload_dir) / "manifest.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_bytes().decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return validate_manifest(data)


def hash_file(path):
    try:
        return sha256_bytes(read_bytes(path))
    except OSError:
        return None


def print_err(message):
    sys.stderr.write("error: %s\n" % message)
    sys.stderr.flush()


def configure_stdio():
    # Windows 管道输出默认 cp936 会把中文打成乱码;与 hook 核心一致,统一 UTF-8。
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def is_executable_hook(path):
    """镜像 dispatcher(cygwin -x)的可执行判定:POSIX 看 x 位;
    Windows 上原生 python 的 os.access X_OK 基本恒真不可靠,按 MSYS 内容魔法
    (shebang 或 MZ/PE 二进制)近似。"""
    try:
        if os.name == "nt":
            head = read_bytes(path)[:4]
            return head.startswith(b"#!") or head.startswith(b"MZ")
        return os.access(str(path), os.X_OK)
    except OSError:
        return False


class Inspection:
    """现场勘查结果。ownership 分类:

    pre-push: absent / dispatcher / legacy-shim / unknown
    payload dir: absent / ours / foreign
    chain entry: absent / ours / foreign
    """

    def __init__(self, hooks_dir):
        self.hooks_dir = Path(hooks_dir)
        self.prepush = self.hooks_dir / "pre-push"
        self.chain_dir = self.hooks_dir / CHAIN_DIRNAME
        self.chain_entry = self.chain_dir / CHAIN_ENTRY_NAME
        self.migrated = self.chain_dir / MIGRATED_NAME
        self.payload_dir = self.hooks_dir / PAYLOAD_DIRNAME

        self.prepush_kind = "absent"
        self.prepush_data = None
        if lexists(self.prepush):
            if is_dir_no_link(self.prepush):
                raise DeployError("hooks/pre-push 是目录,拒绝操作: %s" % self.prepush)
            try:
                self.prepush_data = read_bytes(self.prepush)
            except OSError:
                self.prepush_data = None
            if self.prepush_data is not None and DISPATCHER_MARK.encode() in self.prepush_data:
                self.prepush_kind = "dispatcher"
            elif self.prepush_data is not None and LEGACY_SHIM_MARK.encode() in self.prepush_data:
                self.prepush_kind = "legacy-shim"
            else:
                self.prepush_kind = "unknown"

        self.payload_kind = "absent"
        self.manifest = None
        if lexists(self.payload_dir):
            if not is_dir_no_link(self.payload_dir):
                self.payload_kind = "foreign"
            else:
                self.manifest = load_manifest(self.payload_dir)
                self.payload_kind = "ours" if self.manifest else "foreign"

        self.chain_kind = "absent"
        if lexists(self.chain_entry):
            try:
                data = read_bytes(self.chain_entry)
                self.chain_kind = "ours" if CHAIN_MARK.encode() in data else "foreign"
            except OSError:
                self.chain_kind = "foreign"

        if lexists(self.chain_dir) and not os.path.isdir(str(self.chain_dir)):
            raise DeployError("hooks/pre-push.d 存在但不是目录,拒绝操作: %s" % self.chain_dir)

    def executable_chain_entries(self):
        """链目录中按 LC_ALL=C(即字节序)排序、会被 dispatcher 执行的条目名。"""
        if not os.path.isdir(str(self.chain_dir)):
            return []
        names = []
        for name in sorted(os.listdir(str(self.chain_dir))):
            path = self.chain_dir / name
            if name.endswith(".sample"):
                continue
            if not os.path.isfile(str(path)):
                continue
            if is_executable_hook(path):
                names.append(name)
        return names


# ---------------------------------------------------------------------------
# install
# ---------------------------------------------------------------------------


def cmd_install(args):
    repo = Path(args.repo)
    if not repo.is_dir():
        raise DeployError("仓库路径不存在: %s" % repo)
    ensure_git_repo(repo)
    hooks_dir = resolve_hooks_dir(repo)
    hooks_dir.mkdir(parents=True, exist_ok=True)
    source = load_source_payload(args.source_root)
    insp = Inspection(hooks_dir)

    errors = []

    # --- preflight:payload dir ---
    payload_action = "create"
    if insp.payload_kind == "ours":
        if _payload_matches_source(insp, source) and _entry_matches_source(insp, source):
            payload_action = "keep"
        else:
            errors.append(
                "已安装 author-drift-guard 但内容与源不一致;请用 update 显式更新: %s" % insp.payload_dir
            )
    elif insp.payload_kind == "foreign":
        if args.force:
            # force 语义是"备份后重建"而非删除:内容完整保留在备份路径
            payload_action = "backup-create"
        else:
            errors.append(
                "payload 目录存在但无法证明归属,拒绝操作: %s(确认后可显式 force 备份后重建)" % insp.payload_dir
            )

    # --- preflight:chain entry ---
    chain_action = "create"
    if insp.chain_kind == "ours":
        chain_action = "replace-if-differs"
    elif insp.chain_kind == "foreign":
        if args.force:
            chain_action = "backup-replace"
        else:
            errors.append(
                "链入口已存在且无 ownership 标记,拒绝覆盖: %s(确认后可用 force 备份后重建)" % insp.chain_entry
            )

    # --- preflight:pre-push ---
    prepush_action = "create-dispatcher"
    if insp.prepush_kind == "dispatcher":
        prepush_action = "replace-if-differs"
    elif insp.prepush_kind == "legacy-shim":
        prepush_action = "migrate-legacy"
    elif insp.prepush_kind == "unknown":
        if not args.migrate_existing:
            errors.append(
                "hooks/pre-push 已存在未知第三方 hook,拒绝覆盖: %s\n"
                "  处置方式:1) 人工合并其逻辑后重试;2) 显式加 --migrate-existing\n"
                "  将其迁移为 pre-push.d/%s(保留备份,按链序最后执行)" % (insp.prepush, MIGRATED_NAME)
            )
        elif lexists(insp.migrated):
            errors.append("迁移目标已存在,拒绝迁移: %s(请人工处理链目录)" % insp.migrated)
        else:
            prepush_action = "migrate-third-party"

    if errors:
        for line in errors:
            print_err(line)
        raise SystemExit(1)

    # --- commit phase ---
    # 顺序设计:
    #   1. 先写不触碰现有状态的东西(payload 文件、chain entry、staged dispatcher);
    #   2. 再做迁移等改变现状的动作;
    #   3. 写 manifest(此时迁移记录已确定);
    #   4. 最后落 dispatcher——它在语义上"激活"整条链。
    # 迁移完成但 dispatcher 未落位前的任何失败都回滚迁移,
    # 避免第三方 hook 被移进链目录却没有 dispatcher 执行它而静默失效。
    if chain_action == "backup-replace":
        move_to_backup(insp.chain_entry)

    if payload_action == "backup-create":
        move_to_backup(insp.payload_dir)

    if payload_action in ("create", "backup-create"):
        insp.payload_dir.mkdir(parents=True, exist_ok=True)
        for name, data in sorted(source["files"].items()):
            # shell payload 必须带 x 位:POSIX 上 chain entry 以 exec 直接执行,
            # 缺位即 EACCES,fail-closed 阻断一切 push(MSYS 模拟 x 位语义,Windows 全绿覆盖不到)。
            atomic_write(insp.payload_dir / name, data, executable=name in SHELL_PAYLOAD_NAMES)

    chain_data = source["entries"]["chain_entry"]
    if chain_action in ("create", "backup-replace") or (
        chain_action == "replace-if-differs" and hash_file(insp.chain_entry) != sha256_bytes(chain_data)
    ):
        insp.chain_dir.mkdir(parents=True, exist_ok=True)
        atomic_write(insp.chain_entry, chain_data, executable=True)
        print("chain entry installed: %s" % insp.chain_entry)

    dispatcher_data = source["entries"]["dispatcher"]
    need_dispatcher = prepush_action in ("create-dispatcher", "migrate-legacy", "migrate-third-party") or (
        prepush_action == "replace-if-differs" and hash_file(insp.prepush) != sha256_bytes(dispatcher_data)
    )
    staged_dispatcher = None
    if need_dispatcher:
        staged_dispatcher = write_temp_in(hooks_dir, dispatcher_data, "pre-push.staged-", executable=True)

    migration_done = None
    legacy_moved = []
    migrated_records = []
    try:
        if prepush_action == "migrate-legacy":
            legacy_moved = _migrate_legacy_flat(insp)
            migration_done = "legacy"
        elif prepush_action == "migrate-third-party":
            backup = copy_to_backup(insp.prepush)
            insp.chain_dir.mkdir(parents=True, exist_ok=True)
            was_executable = is_executable_hook(insp.prepush)
            digest = hash_file(insp.prepush)
            os.replace(str(insp.prepush), str(insp.migrated))
            try:
                os.chmod(str(insp.migrated), 0o755)
            except OSError:
                pass
            migration_done = "third-party"
            migrated_records.append(
                {
                    "chain_name": MIGRATED_NAME,
                    "sha256": digest,
                    "backup": os.path.basename(backup),
                    "was_executable": bool(was_executable),
                }
            )
            print("migrated third-party hook: pre-push -> pre-push.d/%s" % MIGRATED_NAME)

        # manifest 在迁移之后、dispatcher 落位之前写入
        if payload_action in ("create", "backup-create"):
            manifest = build_manifest(source, migrated_records)
            atomic_write(insp.payload_dir / "manifest.json", manifest_bytes(manifest))
            print("payload installed: %s (version %s)" % (insp.payload_dir, source["version"]))
        elif payload_action == "keep" and migrated_records:
            manifest = dict(insp.manifest)
            manifest["migrated_hooks"] = list(manifest.get("migrated_hooks") or []) + migrated_records
            atomic_write(insp.payload_dir / "manifest.json", manifest_bytes(manifest))

        if staged_dispatcher is not None:
            os.replace(staged_dispatcher, str(insp.prepush))
            staged_dispatcher = None
            print("dispatcher installed: %s" % insp.prepush)
    except BaseException:
        # 回滚迁移:把 99-existing 放回原位、legacy 备份放回原位
        if migration_done == "third-party":
            try:
                os.replace(str(insp.migrated), str(insp.prepush))
                print_err("安装失败,已回滚第三方 hook 迁移")
            except OSError:
                print_err("严重:回滚迁移失败,请人工把 pre-push.d/%s 恢复为 pre-push" % MIGRATED_NAME)
        if migration_done == "legacy":
            for name, backup in legacy_moved:
                target = insp.hooks_dir / name
                try:
                    if not lexists(target):
                        shutil.move(backup, str(target))
                except OSError:
                    print_err("严重:legacy 回滚失败,备份在 %s" % backup)
        if staged_dispatcher is not None:
            try:
                os.unlink(staged_dispatcher)
            except OSError:
                pass
        raise

    if staged_dispatcher is not None:
        try:
            os.unlink(staged_dispatcher)
        except OSError:
            pass

    if payload_action == "keep" and not need_dispatcher and not migrated_records:
        print("already current: %s" % insp.payload_dir)
    print("install complete.")


def _payload_matches_source(insp, source):
    for name, data in sorted(source["files"].items()):
        if hash_file(insp.payload_dir / name) != sha256_bytes(data):
            return False
    return True


def _entry_matches_source(insp, source):
    if hash_file(insp.prepush) != sha256_bytes(source["entries"]["dispatcher"]):
        return False
    if hash_file(insp.chain_entry) != sha256_bytes(source["entries"]["chain_entry"]):
        return False
    return True


def _migrate_legacy_flat(insp):
    """Slice D 之前的扁平安装(pre-push shim + author_drift_guard.py + mechanism.json
    直接在 hooks 目录)备份后让位给 dispatcher 布局。这些都是本工具自己的文件,
    通过 shim 标记识别所有权;备份保留不删除。返回 (name, backup) 列表供回滚。"""
    moved = []
    for name in ["author_drift_guard.py", "mechanism.json"]:
        path = insp.hooks_dir / name
        if lexists(path) and not os.path.isdir(str(path)):
            moved.append((name, move_to_backup(path)))
    # pre-push shim 最后移动(它是所有权判定的关键文件)
    moved.append(("pre-push", move_to_backup(insp.prepush)))
    print("legacy flat install backed up: %s" % ", ".join(name for name, _ in moved))
    return moved


# ---------------------------------------------------------------------------
# update
# ---------------------------------------------------------------------------


def cmd_update(args):
    repo = Path(args.repo)
    if not repo.is_dir():
        raise DeployError("仓库路径不存在: %s" % repo)
    ensure_git_repo(repo)
    hooks_dir = resolve_hooks_dir(repo)
    insp = Inspection(hooks_dir)
    source = load_source_payload(args.source_root)

    if insp.payload_kind != "ours":
        if insp.payload_kind == "foreign":
            raise DeployError("payload 目录无法证明归属,拒绝更新: %s" % insp.payload_dir)
        raise DeployError("未安装 author-drift-guard;请先用 install")

    if insp.prepush_kind == "unknown":
        raise DeployError(
            "hooks/pre-push 已被未知 hook 占据,安装处于混合态;请人工处理后重装: %s" % insp.prepush
        )

    # preflight:验证现有安装未被手工修改(被修改需显式 force,替换前会备份)
    modified = _modified_components(insp)
    if modified and not args.force:
        raise DeployError(
            "以下组件与 manifest 记录不一致(可能被手工修改),拒绝静默替换:%s\n"
            "  确认后可显式加 force,被替换内容会先备份" % "".join("\n  - " + m for m in modified)
        )

    if _payload_matches_source(insp, source) and _entry_matches_source(insp, source):
        print("already current: %s (version %s)" % (insp.payload_dir, insp.manifest.get("version")))
        return

    # staging:先完整写入暂存目录并校验,再交换
    staging = insp.hooks_dir / ("%s.staging-%s" % (PAYLOAD_DIRNAME, os.getpid()))
    if lexists(staging):
        shutil.rmtree(str(staging))
    staging.mkdir(parents=True)
    migrated_existing = list(insp.manifest.get("migrated_hooks") or [])
    new_manifest = build_manifest(source, migrated_existing)
    try:
        for name, data in sorted(source["files"].items()):
            atomic_write(staging / name, data, executable=name in SHELL_PAYLOAD_NAMES)
        atomic_write(staging / "manifest.json", manifest_bytes(new_manifest))
        for name, data in sorted(source["files"].items()):
            if hash_file(staging / name) != sha256_bytes(data):
                raise DeployError("staging 校验失败: %s" % name)
    except BaseException:
        shutil.rmtree(str(staging), ignore_errors=True)
        raise

    backup_dir = insp.hooks_dir / (
        "%s.pre-update-backup-%s" % (PAYLOAD_DIRNAME, datetime.datetime.now().strftime("%Y%m%d%H%M%S"))
    )
    # 交换:rename 是同目录原子操作;第二步失败时回滚第一步
    try:
        os.rename(str(insp.payload_dir), str(backup_dir))
    except OSError as exc:
        shutil.rmtree(str(staging), ignore_errors=True)
        raise DeployError("更新失败(无法移开旧 payload,未做任何改动): %s" % exc)
    try:
        os.rename(str(staging), str(insp.payload_dir))
    except OSError as exc:
        try:
            os.rename(str(backup_dir), str(insp.payload_dir))
            raise DeployError("更新交换失败,已回滚原安装: %s" % exc)
        except OSError:
            raise DeployError(
                "严重:更新交换失败且回滚失败,原 payload 在 %s,请人工恢复: %s" % (backup_dir, exc)
            )

    # entry 更新:chain entry 先于 dispatcher。被手工修改且 force 的组件替换前备份。
    entry_manifest = insp.manifest.get("entry") or {}
    try:
        for target, key, recorded_key in [
            (insp.chain_entry, "chain_entry", "chain_entry_sha256"),
            (insp.prepush, "dispatcher", "dispatcher_sha256"),
        ]:
            desired = source["entries"][key]
            if hash_file(target) == sha256_bytes(desired):
                continue
            if lexists(target) and hash_file(target) != entry_manifest.get(recorded_key):
                # 与 manifest 记录不一致 = 手工修改过,替换前备份
                move_to_backup(target)
            if target == insp.chain_entry:
                insp.chain_dir.mkdir(parents=True, exist_ok=True)
            atomic_write(target, desired, executable=True)
            print("updated: %s" % target)
    except BaseException as exc:
        print_err("entry 更新失败(%s);payload 已更新为 %s,请用 status 检查现场" % (exc, source["version"]))
        raise SystemExit(1)

    print("backup of previous payload: %s" % backup_dir)
    print("update complete: version %s" % source["version"])


def _modified_components(insp):
    """与 manifest 记录不一致的组件描述列表。"""
    modified = []
    manifest = insp.manifest or {}
    for name, recorded in sorted((manifest.get("payload_files") or {}).items()):
        path = insp.payload_dir / name
        digest = hash_file(path)
        if digest is None:
            modified.append("payload 缺失: %s" % path)
        elif digest != recorded:
            modified.append("payload 被修改: %s" % path)
    entry = manifest.get("entry") or {}
    if entry.get("dispatcher_sha256") and insp.prepush_kind == "dispatcher":
        if hash_file(insp.prepush) != entry["dispatcher_sha256"]:
            modified.append("dispatcher 被修改: %s" % insp.prepush)
    if entry.get("chain_entry_sha256") and insp.chain_kind == "ours":
        if hash_file(insp.chain_entry) != entry["chain_entry_sha256"]:
            modified.append("chain entry 被修改: %s" % insp.chain_entry)
    return modified


# ---------------------------------------------------------------------------
# uninstall
# ---------------------------------------------------------------------------


def cmd_uninstall(args):
    repo = Path(args.repo)
    if not repo.is_dir():
        raise DeployError("仓库路径不存在: %s" % repo)
    ensure_git_repo(repo)
    hooks_dir = resolve_hooks_dir(repo)
    insp = Inspection(hooks_dir)

    if insp.payload_kind == "foreign":
        raise DeployError("payload 目录无法证明归属,拒绝卸载: %s" % insp.payload_dir)
    if insp.payload_kind != "ours" and insp.prepush_kind != "dispatcher" and insp.chain_kind != "ours":
        raise DeployError("未找到可证明归属的 author-drift-guard 安装,未做任何改动")

    modified = _modified_components(insp)
    if modified and not args.force:
        raise DeployError(
            "以下组件与 manifest 记录不一致(可能被手工修改),拒绝静默删除:%s\n"
            "  确认后可显式加 force,被删除内容会先备份" % "".join("\n - " + m for m in modified)
        )

    # 链处置决策:移除本工具链入口后还剩什么可执行条目
    entries = insp.executable_chain_entries()
    remaining = [n for n in entries if n != CHAIN_ENTRY_NAME]
    keep_dispatcher = False
    restore_migrated = False
    if insp.prepush_kind == "dispatcher":
        if len(remaining) == 1 and remaining[0] == MIGRATED_NAME:
            restore_migrated = True
        elif len(remaining) > 0:
            keep_dispatcher = True

    incomplete = []

    # 1. 恢复场景先备好内容副本(恢复失败不能丢用户 hook)
    restore_tmp = None
    if restore_migrated and lexists(insp.migrated):
        restore_tmp = write_temp_in(insp.hooks_dir, read_bytes(insp.migrated), "pre-push.restore-", executable=True)

    # 2. dispatcher:除非需要保留,否则移除(被修改且 force 时先备份)
    if insp.prepush_kind == "dispatcher" and not keep_dispatcher:
        try:
            if any(item.endswith(str(insp.prepush)) for item in modified) and args.force:
                move_to_backup(insp.prepush)
            else:
                os.unlink(str(insp.prepush))
            print("removed dispatcher: %s" % insp.prepush)
        except FileNotFoundError:
            pass
        except OSError as exc:
            if restore_tmp:
                os.unlink(restore_tmp)
            raise DeployError("无法移除 dispatcher: %s" % exc)
    elif insp.prepush_kind == "dispatcher" and keep_dispatcher:
        print(
            "warning: pre-push.d 中仍有其他可执行条目(%s);dispatcher 保留以继续服务它们。\n"
            "如需完全移除,请先清空链目录后重新运行 uninstall。" % ", ".join(remaining)
        )

    # 3. 恢复迁移的第三方 hook 为常规 pre-push
    if restore_tmp is not None:
        if lexists(insp.prepush):
            # dispatcher 已移除后理论上不占位;防御:绝不覆盖现存文件
            os.unlink(restore_tmp)
            incomplete.append("pre-push 路径被占用,无法恢复 %s;该文件仍在链目录" % MIGRATED_NAME)
        else:
            os.replace(restore_tmp, str(insp.prepush))
            try:
                os.unlink(str(insp.migrated))
            except FileNotFoundError:
                pass
            print("restored migrated hook: pre-push.d/%s -> pre-push" % MIGRATED_NAME)

    # 4. chain entry
    if insp.chain_kind == "ours":
        try:
            if any(item.endswith(str(insp.chain_entry)) for item in modified) and args.force:
                move_to_backup(insp.chain_entry)
            else:
                os.unlink(str(insp.chain_entry))
            print("removed chain entry: %s" % insp.chain_entry)
        except FileNotFoundError:
            pass

    # 5. payload 文件:只删 manifest 记录且校验匹配的;manifest 最后删
    if insp.payload_kind == "ours":
        manifest = insp.manifest or {}
        for name, recorded in sorted((manifest.get("payload_files") or {}).items()):
            path = insp.payload_dir / name
            if not lexists(path):
                continue
            if hash_file(path) != recorded:
                if args.force:
                    move_to_backup(path, dest_dir=insp.hooks_dir)
                else:
                    incomplete.append("payload 被修改未删除: %s" % path)
                continue
            os.unlink(str(path))
        manifest_path = insp.payload_dir / "manifest.json"
        if lexists(manifest_path):
            os.unlink(str(manifest_path))
        if os.path.isdir(str(insp.payload_dir)):
            leftovers = os.listdir(str(insp.payload_dir))
            if leftovers:
                incomplete.append(
                    "payload 目录有未知遗留文件,未删除目录: %s(%s)"
                    % (insp.payload_dir, ", ".join(sorted(leftovers)))
                )
            else:
                os.rmdir(str(insp.payload_dir))
                print("removed payload dir: %s" % insp.payload_dir)

    # 6. 链目录:空则移除
    if os.path.isdir(str(insp.chain_dir)) and not keep_dispatcher:
        if not os.listdir(str(insp.chain_dir)):
            os.rmdir(str(insp.chain_dir))
            print("removed chain dir: %s" % insp.chain_dir)

    if incomplete:
        for line in incomplete:
            print_err(line)
        print_err("uninstall incomplete")
        raise SystemExit(1)
    print("uninstall complete.")


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


def cmd_status(args):
    repo = Path(args.repo)
    if not repo.is_dir():
        raise DeployError("仓库路径不存在: %s" % repo)
    ensure_git_repo(repo)
    hooks_dir = resolve_hooks_dir(repo)
    insp = Inspection(hooks_dir)
    source = None
    source_error = None
    try:
        source = load_source_payload(args.source_root)
    except Exception as exc:  # status 不因源缺失而失败,但如实报告
        source_error = str(exc)

    broken = []
    print("repo: %s" % repo)
    print("hooks dir: %s" % hooks_dir)

    if insp.prepush_kind == "legacy-shim":
        print("pre-push: legacy flat shim(旧版扁平安装;重新 install 可迁移为 dispatcher 布局)")
    else:
        print("pre-push: %s" % insp.prepush_kind)
    print("payload dir: %s" % insp.payload_kind)
    print("chain entry: %s" % insp.chain_kind)

    if insp.prepush_kind == "dispatcher" and insp.payload_kind != "ours":
        broken.append("dispatcher 存在但 payload 缺失或不可证明归属(安装不完整)")
    if insp.chain_kind == "ours" and insp.payload_kind != "ours":
        broken.append("chain entry 存在但 payload 缺失或不可证明归属(安装不完整)")

    if insp.payload_kind == "ours":
        manifest = insp.manifest
        print("installed version: %s" % manifest.get("version"))
        print("installed at: %s" % manifest.get("installed_at"))
        print("source commit: %s" % ((manifest.get("source") or {}).get("commit") or "unknown"))
        print("dispatcher strategy: %s" % ((manifest.get("entry") or {}).get("dispatcher_strategy") or "unknown"))
        modified = _modified_components(insp)
        if modified:
            broken.extend(modified)
        else:
            print("integrity: ok(manifest 校验全部匹配)")
        migrated = manifest.get("migrated_hooks") or []
        for record in migrated:
            present = lexists(insp.chain_dir / record.get("chain_name", ""))
            print("migrated hook: %s (%s)" % (record.get("chain_name"), "present" if present else "MISSING"))
            if not present:
                broken.append("迁移记录中的 hook 缺失: %s" % record.get("chain_name"))
        if source:
            if _payload_matches_source(insp, source) and _entry_matches_source(insp, source):
                print("currency: current(与源一致,版本 %s)" % source["version"])
            else:
                print("currency: UPDATE AVAILABLE(源版本 %s 与安装内容不一致)" % source["version"])
    elif insp.payload_kind == "absent" and insp.prepush_kind == "absent" and insp.chain_kind == "absent":
        print("not installed")
        raise SystemExit(1)
    elif insp.payload_kind == "foreign":
        broken.append("payload 目录无法证明归属")

    entries = insp.executable_chain_entries()
    if entries:
        print("chain entries (execution order): %s" % ", ".join(entries))
    elif os.path.isdir(str(insp.chain_dir)):
        print("chain entries: none executable")

    if source_error:
        print("source: unavailable(%s)" % source_error)

    if broken:
        for line in broken:
            print_err("broken: %s" % line)
        print_err("status: broken")
        raise SystemExit(1)
    print("status: ok")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def build_parser():
    parser = argparse.ArgumentParser(
        prog="deploy.py",
        description="author-drift-guard hook deployment engine (CR-0002 Slice D)",
    )
    parser.add_argument("command", choices=["install", "update", "uninstall", "status"])
    parser.add_argument("repo", help="目标仓库路径")
    parser.add_argument(
        "--migrate-existing",
        action="store_true",
        help="显式同意把未知第三方 pre-push 迁移为 pre-push.d/%s" % MIGRATED_NAME,
    )
    parser.add_argument("--force", action="store_true", help="冲突/被修改组件先备份再替换或删除")
    parser.add_argument("--source-root", default=str(source_root_default()), help="源仓库根目录(默认本文件上级目录)")
    return parser


def main(argv=None):
    if sys.version_info < (3, 8):
        sys.stderr.write("error: deploy.py 需要 Python >= 3.8\n")
        return 1
    configure_stdio()
    args = build_parser().parse_args(argv)
    handlers = {
        "install": cmd_install,
        "update": cmd_update,
        "uninstall": cmd_uninstall,
        "status": cmd_status,
    }
    try:
        handlers[args.command](args)
    except DeployError as exc:
        print_err(str(exc))
        return 1
    except SystemExit as exc:
        return int(exc.code or 0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
