#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CR-0002 Slice D deployment tests: dispatcher chain, versioned payload,
manifest lifecycle, migration, safe uninstall, update/status.

These tests run the real deploy engine and (for a few end-to-end cases) real
git pushes inside throwaway repositories. They must never touch the developer's
real skill mounts or repository hooks.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "hooks" / "deploy.py"
BASH = shutil.which("bash")


def decode(data):
    return data.decode("utf-8", "replace")


def write(path, text, executable=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    if executable:
        try:
            os.chmod(str(path), 0o755)
        except OSError:
            pass


def write_bytes(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "wb") as handle:
        handle.write(data)


class DeployTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="adg-deploy-test-"))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.empty_gitconfig = self.tmp / "empty-gitconfig"
        self.empty_gitconfig.write_text("", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def env(self, extra=None):
        env = os.environ.copy()
        env.update(
            {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": str(self.empty_gitconfig),
                "HOME": str(self.home),
                "USERPROFILE": str(self.home),
            }
        )
        env.pop("GIT_AUTHOR_NAME", None)
        env.pop("GIT_AUTHOR_EMAIL", None)
        env.pop("GIT_COMMITTER_NAME", None)
        env.pop("GIT_COMMITTER_EMAIL", None)
        if extra:
            env.update(extra)
        return env

    def run_cmd(self, args, cwd=None, input_text=None, check=True, extra_env=None):
        proc = subprocess.run(
            [str(a) for a in args],
            cwd=str(cwd) if cwd else None,
            input=input_text.encode("utf-8") if isinstance(input_text, str) else input_text,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=self.env(extra_env),
        )
        proc.stdout = decode(proc.stdout or b"")
        proc.stderr = decode(proc.stderr or b"")
        if check and proc.returncode != 0:
            raise AssertionError(
                "command failed: %s\nrc=%s\nstdout=%s\nstderr=%s" % (args, proc.returncode, proc.stdout, proc.stderr)
            )
        return proc

    def deploy(self, command, repo, *extra, check=True):
        return self.run_cmd(
            [sys.executable, str(DEPLOY), command, str(repo), "--source-root", str(self.source_root())] + list(extra),
            check=check,
        )

    def deploy_real_source(self, command, repo, *extra, check=True):
        return self.run_cmd(
            [sys.executable, str(DEPLOY), command, str(repo), "--source-root", str(ROOT)] + list(extra),
            check=check,
        )

    _source_cache = None

    def source_root(self):
        # deploy.py 需要 source root 里有 hooks/pre-push、hooks/author_drift_guard.py、
        # hooks/dispatcher、hooks/chain-entry、mechanism.json。直接复用真实仓库源;
        # 需要修改源的测试用 copy_source()。
        return ROOT

    def copy_source(self, name="source-copy"):
        dst = self.tmp / name
        (dst / "hooks").mkdir(parents=True)
        for rel in ["hooks/pre-push", "hooks/author_drift_guard.py", "hooks/dispatcher", "hooks/chain-entry", "mechanism.json"]:
            shutil.copy2(str(ROOT / rel), str(dst / rel))
        return dst

    def git(self, repo, *args, **kwargs):
        return self.run_cmd(["git"] + list(args), cwd=repo, **kwargs)

    def init_repo(self, name="repo", configure=True):
        repo = self.tmp / name
        self.run_cmd(["git", "init", "--initial-branch=main", str(repo)])
        if configure:
            self.git(repo, "config", "user.name", "Laptop User")
            self.git(repo, "config", "user.email", "laptop@example.com")
            self.git(repo, "config", "commit.gpgsign", "false")
        return repo

    def init_remote(self, name="remote.git"):
        remote = self.tmp / name
        self.run_cmd(["git", "init", "--bare", "--initial-branch=main", str(remote)])
        return remote

    def commit_file(self, repo, filename, content, message):
        write(repo / filename, content)
        self.git(repo, "add", filename)
        self.git(repo, "commit", "-m", message)

    def hooks_dir(self, repo):
        proc = self.git(repo, "rev-parse", "--git-path", "hooks")
        text = proc.stdout.strip()
        path = Path(text)
        if not path.is_absolute():
            path = Path(repo) / text
        return path

    def dispatcher_path(self, repo):
        return self.hooks_dir(repo) / "pre-push"

    def payload_dir(self, repo):
        return self.hooks_dir(repo) / "author-drift-guard"

    def chain_dir(self, repo):
        return self.hooks_dir(repo) / "pre-push.d"

    def read_manifest(self, repo):
        return json.loads((self.payload_dir(repo) / "manifest.json").read_bytes().decode("utf-8"))

    def run_dispatcher(self, repo, args=("origin", "https://example.com/x"), input_text="", check=False):
        dispatcher = self.dispatcher_path(repo)
        return self.run_cmd(
            [BASH, str(dispatcher)] + list(args),
            cwd=repo,
            input_text=input_text,
            check=check,
        )


STDIN_LINE = "refs/heads/main %s refs/heads/main %s\n"


class InstallLayoutTests(DeployTestCase):
    def test_install_layout_complete_and_manifest_closed_fields(self):
        repo = self.init_repo()
        proc = self.deploy("install", repo)
        self.assertEqual(0, proc.returncode, proc.stderr)

        dispatcher = self.dispatcher_path(repo)
        self.assertTrue(dispatcher.is_file())
        text = dispatcher.read_bytes().decode("utf-8")
        self.assertIn("author-drift-guard:dispatcher:v1", text)
        self.assertIn("author-drift-guard:dispatcher-strategy:", text)

        payload = self.payload_dir(repo)
        for name in ["pre-push", "author_drift_guard.py", "mechanism.json", "manifest.json"]:
            with self.subTest(payload=name):
                self.assertTrue((payload / name).is_file(), name)

        chain_entry = self.chain_dir(repo) / "10-author-drift-guard"
        self.assertTrue(chain_entry.is_file())
        self.assertIn("author-drift-guard:chain-entry:v1", chain_entry.read_bytes().decode("utf-8"))

        manifest = self.read_manifest(repo)
        self.assertEqual(
            {
                "manifest_type",
                "manifest_version",
                "tool",
                "version",
                "installed_at",
                "source",
                "payload_files",
                "entry",
                "migrated_hooks",
            },
            set(manifest.keys()),
        )
        self.assertEqual("author-drift-guard.install-manifest", manifest["manifest_type"])
        self.assertEqual(1, manifest["manifest_version"])
        self.assertEqual("0.1.0", manifest["version"])
        self.assertEqual([], manifest["migrated_hooks"])
        self.assertIn("dispatcher_strategy", manifest["entry"])
        # manifest 不记录本机隐私路径
        self.assertNotIn(str(ROOT), json.dumps(manifest))
        self.assertNotIn(str(self.tmp), json.dumps(manifest))

    def test_install_idempotent(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        proc = self.deploy("install", repo)
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("already current", proc.stdout)

    def test_install_refuses_unknown_hook_even_with_force(self):
        repo = self.init_repo()
        hook = self.dispatcher_path(repo)
        write(hook, "#!/bin/sh\necho third-party\n", executable=True)

        for extra in [[], ["--force"]]:
            with self.subTest(force=bool(extra)):
                proc = self.deploy("install", repo, *extra, check=False)
                self.assertNotEqual(0, proc.returncode)
                self.assertIn("拒绝覆盖", proc.stderr)
                self.assertIn("#!/bin/sh\necho third-party\n", hook.read_bytes().decode("utf-8"))
                self.assertFalse((self.chain_dir(repo)).exists())

    def test_install_migrate_existing_records_manifest_and_backup(self):
        repo = self.init_repo()
        hook = self.dispatcher_path(repo)
        write(hook, "#!/bin/sh\necho third-party $1\n", executable=True)

        proc = self.deploy("install", repo, "--migrate-existing")
        self.assertEqual(0, proc.returncode, proc.stderr)

        migrated = self.chain_dir(repo) / "99-existing"
        self.assertTrue(migrated.is_file())
        self.assertIn("third-party", migrated.read_bytes().decode("utf-8"))
        backups = [p for p in self.hooks_dir(repo).iterdir() if p.name.startswith("pre-push.author-drift-guard-backup-")]
        self.assertEqual(1, len(backups))
        self.assertIn("third-party", backups[0].read_bytes().decode("utf-8"))

        manifest = self.read_manifest(repo)
        self.assertEqual(1, len(manifest["migrated_hooks"]))
        record = manifest["migrated_hooks"][0]
        self.assertEqual("99-existing", record["chain_name"])
        self.assertEqual(backups[0].name, record["backup"])
        self.assertTrue(record["was_executable"])
        # 原 pre-push 已被 dispatcher 取代
        self.assertIn("dispatcher:v1", hook.read_bytes().decode("utf-8"))

    def test_install_migrate_collision_refused(self):
        repo = self.init_repo()
        hook = self.dispatcher_path(repo)
        write(hook, "#!/bin/sh\necho third-party\n", executable=True)
        write(self.chain_dir(repo) / "99-existing", "#!/bin/sh\necho other\n", executable=True)

        proc = self.deploy("install", repo, "--migrate-existing", check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("迁移目标已存在", proc.stderr)
        self.assertIn("third-party", hook.read_bytes().decode("utf-8"))

    def test_install_legacy_flat_migration_backs_up(self):
        repo = self.init_repo()
        hooks = self.hooks_dir(repo)
        hooks.mkdir(parents=True, exist_ok=True)
        # Slice H 之前的扁平安装:shim + core + mechanism.json 直接放 hooks 目录
        shutil.copy2(str(ROOT / "hooks" / "pre-push"), str(hooks / "pre-push"))
        shutil.copy2(str(ROOT / "hooks" / "author_drift_guard.py"), str(hooks / "author_drift_guard.py"))
        shutil.copy2(str(ROOT / "mechanism.json"), str(hooks / "mechanism.json"))

        proc = self.deploy("install", repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("dispatcher:v1", (hooks / "pre-push").read_bytes().decode("utf-8"))
        self.assertFalse((hooks / "author_drift_guard.py").exists())
        backups = sorted(p.name for p in hooks.iterdir() if "author-drift-guard-backup" in p.name)
        self.assertTrue(any(name.startswith("pre-push.") for name in backups), backups)
        self.assertTrue(any(name.startswith("author_drift_guard.py.") for name in backups), backups)
        self.assertIn("legacy flat install backed up", proc.stdout)

    def test_install_refuses_foreign_payload_dir(self):
        repo = self.init_repo()
        payload = self.payload_dir(repo)
        payload.mkdir(parents=True)
        write(payload / "random.txt", "foreign\n")

        proc = self.deploy("install", repo, check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("无法证明归属", proc.stderr)
        self.assertTrue((payload / "random.txt").exists())

    def test_install_force_backs_up_foreign_payload_dir(self):
        repo = self.init_repo()
        payload = self.payload_dir(repo)
        payload.mkdir(parents=True)
        write(payload / "random.txt", "foreign\n")

        proc = self.deploy("install", repo, "--force")

        self.assertEqual(0, proc.returncode, proc.stderr)
        # 原目录未被删除,而是完整备份;新 payload 正常安装
        backups = [p for p in self.hooks_dir(repo).iterdir() if p.name.startswith("author-drift-guard.author-drift-guard-backup-")]
        self.assertEqual(1, len(backups))
        self.assertTrue((backups[0] / "random.txt").exists())
        self.assertTrue((payload / "manifest.json").exists())

    def test_install_refuses_outdated_installation_and_points_to_update(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        # 篡改 payload 内容模拟版本漂移
        target = self.payload_dir(repo) / "mechanism.json"
        write(target, '{"id":"author-drift-guard","version":"0.0.0-changed"}\n')

        proc = self.deploy("install", repo, check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("update", proc.stderr)


@unittest.skipUnless(BASH, "bash unavailable")
class DispatcherMechanicsTests(DeployTestCase):
    def make_hook(self, repo, name, body):
        path = self.chain_dir(repo) / name
        write(path, "#!/bin/sh\n" + body, executable=True)
        return path

    def install_and_strip_guard(self, repo):
        """安装后摘掉本工具链入口,纯测第三方链机制。"""
        self.deploy("install", repo)
        own = self.chain_dir(repo) / "10-author-drift-guard"
        if own.exists():
            own.unlink()

    def test_dispatcher_forwards_args_and_full_stdin_to_each_child(self):
        repo = self.init_repo()
        self.install_and_strip_guard(repo)
        body = 'echo "got:$1|$2" >> chain-out.txt\ncat >> chain-out.txt\necho "end" >> chain-out.txt\n'
        self.make_hook(repo, "10-first", body)
        self.make_hook(repo, "20-second", body)

        lines = STDIN_LINE % ("a" * 40, "0" * 40) + STDIN_LINE % ("b" * 40, "0" * 40)
        proc = self.run_dispatcher(repo, args=("myremote", "myurl"), input_text=lines)

        self.assertEqual(0, proc.returncode, proc.stderr)
        output = (repo / "chain-out.txt").read_bytes().decode("utf-8")
        blocks = output.split("end\n")
        # 两个子 hook 都拿到完整原始 stdin 与参数
        self.assertIn("got:myremote|myurl\n" + lines, blocks[0] + "\n")
        self.assertIn("got:myremote|myurl\n" + lines, blocks[1] + "\n")

    def test_dispatcher_order_stable_byte_sorted(self):
        repo = self.init_repo()
        self.install_and_strip_guard(repo)
        for name in ["20-zz", "02-a", "10-b", "99-existing"]:
            self.make_hook(repo, name, 'echo "%s" >> order.txt\n' % name)

        proc = self.run_dispatcher(repo, input_text="")

        self.assertEqual(0, proc.returncode, proc.stderr)
        order = (repo / "order.txt").read_bytes().decode("utf-8").split()
        self.assertEqual(["02-a", "10-b", "20-zz", "99-existing"], order)

    def test_dispatcher_empty_chain_exits_zero(self):
        repo = self.init_repo()
        self.install_and_strip_guard(repo)
        # 链目录存在但为空
        proc = self.run_dispatcher(repo, input_text="")
        self.assertEqual(0, proc.returncode, proc.stderr)
        # 链目录不存在也放行
        shutil.rmtree(str(self.chain_dir(repo)))
        proc = self.run_dispatcher(repo, input_text="")
        self.assertEqual(0, proc.returncode, proc.stderr)

    def test_dispatcher_skips_sample_nonexec_and_dirs_with_notice(self):
        repo = self.init_repo()
        self.install_and_strip_guard(repo)
        write(self.chain_dir(repo) / "05-skip.sample", "#!/bin/sh\necho sample >> ran.txt\n", executable=True)
        # 无 shebang 的纯文本在 MSYS 下不视为可执行
        write(self.chain_dir(repo) / "06-noexec", "echo noexec >> ran.txt\n")
        (self.chain_dir(repo) / "07-dir").mkdir(parents=True, exist_ok=True)
        self.make_hook(repo, "08-run", 'echo ran >> ran.txt\n')

        proc = self.run_dispatcher(repo, input_text="")

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertEqual("ran\n", (repo / "ran.txt").read_bytes().decode("utf-8"))
        self.assertIn("skipping .sample entry: 05-skip.sample", proc.stderr)
        self.assertIn("06-noexec", proc.stderr)
        self.assertIn("07-dir", proc.stderr)

    def test_dispatcher_aggregate_runs_all_and_returns_first_nonzero(self):
        repo = self.init_repo()
        self.install_and_strip_guard(repo)
        self.make_hook(repo, "10-fail", 'echo fail1 >> ran.txt\nexit 3\n')
        self.make_hook(repo, "20-also-fail", 'echo fail2 >> ran.txt\nexit 5\n')
        self.make_hook(repo, "30-pass", 'echo pass >> ran.txt\n')

        proc = self.run_dispatcher(repo, input_text="")

        self.assertEqual(3, proc.returncode, "first non-zero exit code must propagate")
        ran = (repo / "ran.txt").read_bytes().decode("utf-8").split()
        self.assertEqual(["fail1", "fail2", "pass"], ran)

    def test_dispatcher_failfast_variant_stops_after_failure(self):
        # C2-D6 对比:fail-fast 变体在首个失败后不再执行后续子 hook
        repo = self.init_repo()
        self.install_and_strip_guard(repo)
        dispatcher = self.dispatcher_path(repo)
        text = dispatcher.read_bytes().decode("utf-8")
        self.assertIn("strategy=aggregate", text)
        write(dispatcher, text.replace("strategy=aggregate", "strategy=fail-fast"), executable=True)
        self.make_hook(repo, "10-fail", 'echo fail1 >> ran.txt\nexit 3\n')
        self.make_hook(repo, "20-pass", 'echo pass >> ran.txt\n')

        proc = self.run_dispatcher(repo, input_text="")

        self.assertEqual(3, proc.returncode)
        ran = (repo / "ran.txt").read_bytes().decode("utf-8").split()
        self.assertEqual(["fail1"], ran)

    def test_dispatcher_chain_entry_fail_closed_when_payload_missing(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        # 删掉 payload 入口,chain entry 必须 fail-closed 而非静默放行
        (self.payload_dir(repo) / "pre-push").unlink()

        lines = STDIN_LINE % ("a" * 40, "0" * 40)
        proc = self.run_dispatcher(repo, input_text=lines)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("payload", proc.stderr)


class MigrationChainEndToEndTests(DeployTestCase):
    """真实 git push 端到端:链式执行、迁移 hook 行为、失败阻断。"""

    def repo_with_remote(self):
        remote = self.init_remote()
        repo = self.init_repo()
        self.commit_file(repo, "f.txt", "initial\n", "initial")
        self.git(repo, "remote", "add", "origin", str(remote))
        return repo, remote

    def push(self, repo, check=False):
        return self.git(repo, "push", "origin", "main", check=check)

    def test_e2e_clean_push_passes_and_guard_runs(self):
        repo, _ = self.repo_with_remote()
        self.deploy("install", repo)

        proc = self.push(repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("main -> main", proc.stderr)

    def test_e2e_failing_child_hook_blocks_push(self):
        repo, _ = self.repo_with_remote()
        self.deploy("install", repo)
        write(
            self.chain_dir(repo) / "50-always-fail",
            "#!/bin/sh\necho child-failure >&2\nexit 1\n",
            executable=True,
        )

        proc = self.push(repo)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("child-failure", proc.stderr)
        self.assertIn("failed to push", proc.stderr)

    def test_e2e_migrated_third_party_hook_receives_args_and_stdin(self):
        repo, _ = self.repo_with_remote()
        # 先放一个依赖 $1/$2 与 stdin 的第三方 hook(模拟 ai-signature-guard 形态)
        hook = self.dispatcher_path(repo)
        write(
            hook,
            "#!/bin/sh\n"
            'echo "tp-args:$1|$2" >> tp-log.txt\n'
            "cat >> tp-log.txt\n"
            'echo "tp-end" >> tp-log.txt\n',
            executable=True,
        )
        self.deploy("install", repo, "--migrate-existing")

        proc = self.push(repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        log = (repo / "tp-log.txt").read_bytes().decode("utf-8")
        self.assertIn("tp-args:origin|", log)
        self.assertIn("refs/heads/main", log)
        self.assertIn("tp-end", log)

    def test_e2e_python_missing_chain_fail_closed_blocks_push(self):
        repo, _ = self.repo_with_remote()
        self.deploy("install", repo)
        # 伪造 python 全部失效的 PATH:hook shim 必须 fail-closed,dispatcher 传播失败
        fakebin = self.tmp / "fakebin"
        fakebin.mkdir()
        for name in ["python3", "python", "py"]:
            script = fakebin / name
            write(script, "#!/bin/sh\nexit 1\n", executable=True)
            if os.name == "nt":
                write(fakebin / (name + ".exe"), "MZ", executable=False)
        real_path = os.environ.get("PATH", "")
        env_extra = {"PATH": str(fakebin) + os.pathsep + real_path}
        # 让 shim 找不到可用 python:fakebin 里的 python* 直接 exit 1
        proc = self.run_cmd(["git", "push", "origin", "main"], cwd=repo, check=False, extra_env=env_extra)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("fail-closed", proc.stderr)


class UpdateTests(DeployTestCase):
    def test_update_requires_existing_install(self):
        repo = self.init_repo()
        proc = self.deploy("update", repo, check=False)
        self.assertNotEqual(0, proc.returncode)
        self.assertIn("install", proc.stderr)

    def test_update_noop_when_current(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        proc = self.deploy("update", repo)
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("already current", proc.stdout)

    def test_update_applies_source_changes_atomically(self):
        repo = self.init_repo()
        source_copy = self.copy_source()
        self.run_cmd(
            [sys.executable, str(DEPLOY), "install", str(repo), "--source-root", str(source_copy)]
        )
        # 修改源(模拟版本演进):给 shim 加一行注释
        shim = source_copy / "hooks" / "pre-push"
        original = shim.read_bytes()
        write_bytes(shim, original + b"# source-changed\n")

        proc = self.run_cmd(
            [sys.executable, str(DEPLOY), "update", str(repo), "--source-root", str(source_copy)]
        )

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("update complete", proc.stdout)
        installed = (self.payload_dir(repo) / "pre-push").read_bytes()
        self.assertTrue(installed.endswith(b"# source-changed\n"))
        # 旧 payload 备份保留
        backups = [p for p in self.hooks_dir(repo).iterdir() if p.name.startswith("author-drift-guard.pre-update-backup-")]
        self.assertEqual(1, len(backups))
        self.assertTrue((backups[0] / "manifest.json").exists())
        # manifest 哈希与新内容一致
        proc = self.run_cmd(
            [sys.executable, str(DEPLOY), "status", str(repo), "--source-root", str(source_copy)]
        )
        self.assertIn("integrity: ok", proc.stdout)
        self.assertIn("currency: current", proc.stdout)

    def test_update_refuses_user_modified_payload_without_force(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        target = self.payload_dir(repo) / "pre-push"
        write_bytes(target, target.read_bytes() + b"# user-local-change\n")
        source_copy = self.copy_source()
        write_bytes(source_copy / "hooks" / "pre-push", (source_copy / "hooks" / "pre-push").read_bytes() + b"# upstream\n")

        proc = self.run_cmd(
            [sys.executable, str(DEPLOY), "update", str(repo), "--source-root", str(source_copy)],
            check=False,
        )

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("手工修改", proc.stderr)
        self.assertTrue(target.read_bytes().endswith(b"# user-local-change\n"))

    def test_update_force_backs_up_user_modified(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        target = self.payload_dir(repo) / "pre-push"
        write_bytes(target, target.read_bytes() + b"# user-local-change\n")
        source_copy = self.copy_source()
        write_bytes(source_copy / "hooks" / "pre-push", (source_copy / "hooks" / "pre-push").read_bytes() + b"# upstream\n")

        proc = self.run_cmd(
            [sys.executable, str(DEPLOY), "update", str(repo), "--source-root", str(source_copy), "--force"]
        )

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertTrue(target.read_bytes().endswith(b"# upstream\n"))
        backups = [p for p in self.payload_dir(repo).parent.iterdir() if "backup" in p.name]
        self.assertTrue(backups)


class UninstallTests(DeployTestCase):
    def test_uninstall_clean_install_leaves_no_hook(self):
        repo = self.init_repo()
        self.deploy("install", repo)

        proc = self.deploy("uninstall", repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertFalse(self.dispatcher_path(repo).exists())
        self.assertFalse(self.payload_dir(repo).exists())
        self.assertFalse(self.chain_dir(repo).exists())

    def test_uninstall_restores_migrated_hook_roundtrip(self):
        repo = self.init_repo()
        hook = self.dispatcher_path(repo)
        write(hook, "#!/bin/sh\necho original-third-party\n", executable=True)
        original = hook.read_bytes()
        self.deploy("install", repo, "--migrate-existing")
        self.assertIn("dispatcher:v1", hook.read_bytes().decode("utf-8"))

        proc = self.deploy("uninstall", repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("restored migrated hook", proc.stdout)
        self.assertEqual(original, hook.read_bytes())
        self.assertFalse(self.chain_dir(repo).exists())
        self.assertFalse(self.payload_dir(repo).exists())

    def test_uninstall_refuses_modified_payload_without_force(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        target = self.payload_dir(repo) / "author_drift_guard.py"
        write_bytes(target, target.read_bytes() + b"# user-tweak\n")

        proc = self.deploy("uninstall", repo, check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("手工修改", proc.stderr)
        # 什么都没删
        self.assertTrue(target.exists())
        self.assertTrue(self.dispatcher_path(repo).exists())

    def test_uninstall_force_backs_up_modified(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        target = self.payload_dir(repo) / "author_drift_guard.py"
        write_bytes(target, target.read_bytes() + b"# user-tweak\n")

        proc = self.deploy("uninstall", repo, "--force")

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertFalse(self.payload_dir(repo).exists())
        backups = [p for p in self.hooks_dir(repo).iterdir() if "author_drift_guard.py.author-drift-guard-backup" in p.name]
        self.assertEqual(1, len(backups))
        self.assertTrue(backups[0].read_bytes().endswith(b"# user-tweak\n"))

    def test_uninstall_tampered_manifest_refuses_everything(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        # 篡改 manifest(校验和不匹配任何文件):payload 变成无法证明归属
        manifest = self.payload_dir(repo) / "manifest.json"
        write(manifest, '{"manifest_type":"author-drift-guard.install-manifest","hacked":true}\n')

        proc = self.deploy("uninstall", repo, check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue((self.payload_dir(repo) / "author_drift_guard.py").exists())

    def test_uninstall_keeps_dispatcher_when_other_chain_entries(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        write(self.chain_dir(repo) / "50-user-hook", "#!/bin/sh\ntrue\n", executable=True)

        proc = self.deploy("uninstall", repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("dispatcher 保留", proc.stdout)
        self.assertTrue(self.dispatcher_path(repo).exists())
        self.assertIn("dispatcher:v1", self.dispatcher_path(repo).read_bytes().decode("utf-8"))
        # 本工具自己的东西已清掉
        self.assertFalse(self.payload_dir(repo).exists())
        self.assertFalse((self.chain_dir(repo) / "10-author-drift-guard").exists())
        self.assertTrue((self.chain_dir(repo) / "50-user-hook").exists())

    def test_uninstall_nothing_installed_errors(self):
        repo = self.init_repo()
        proc = self.deploy("uninstall", repo, check=False)
        self.assertNotEqual(0, proc.returncode)
        self.assertIn("未做任何改动", proc.stderr)

    def test_uninstall_extra_files_in_payload_dir_incomplete(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        write(self.payload_dir(repo) / "user-notes.txt", "mine\n")

        proc = self.deploy("uninstall", repo, check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("未知遗留文件", proc.stderr)
        self.assertTrue((self.payload_dir(repo) / "user-notes.txt").exists())


class FullRoundtripTests(DeployTestCase):
    """CR-0002 §6 矩阵首项:安装 → 更新 → 卸载 → 回滚 的完整往返。"""

    def test_install_update_uninstall_restore_roundtrip(self):
        repo = self.init_repo()
        # 0. 预置第三方 hook(模拟真实使用环境)
        hook = self.dispatcher_path(repo)
        write(hook, "#!/bin/sh\necho original-third-party\n", executable=True)
        original_bytes = hook.read_bytes()

        # 1. 安装(显式迁移第三方 hook)
        source_copy = self.copy_source()
        proc = self.run_cmd([sys.executable, str(DEPLOY), "install", str(repo), "--source-root", str(source_copy), "--migrate-existing"])
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("dispatcher:v1", hook.read_bytes().decode("utf-8"))
        self.assertTrue((self.chain_dir(repo) / "99-existing").exists())

        # 2. 源演进后更新
        shim = source_copy / "hooks" / "pre-push"
        write_bytes(shim, shim.read_bytes() + b"# v2-line\n")
        proc = self.run_cmd([sys.executable, str(DEPLOY), "update", str(repo), "--source-root", str(source_copy)])
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertTrue((self.payload_dir(repo) / "pre-push").read_bytes().endswith(b"# v2-line\n"))

        # 3. 更新后 status 健康、迁移记录仍在
        proc = self.run_cmd([sys.executable, str(DEPLOY), "status", str(repo), "--source-root", str(source_copy)])
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("migrated hook: 99-existing (present)", proc.stdout)
        self.assertIn("integrity: ok", proc.stdout)

        # 4. 卸载:本工具全部移除
        proc = self.run_cmd([sys.executable, str(DEPLOY), "uninstall", str(repo), "--source-root", str(source_copy)])
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertFalse(self.payload_dir(repo).exists())
        self.assertFalse(self.chain_dir(repo).exists())

        # 5. 回滚:第三方 hook 恢复为常规 pre-push,字节级一致
        self.assertEqual(original_bytes, hook.read_bytes())
        # 迁移备份仍在,现场可审计
        backups = [p for p in self.hooks_dir(repo).iterdir() if "author-drift-guard-backup" in p.name]
        self.assertTrue(backups)


class StatusTests(DeployTestCase):
    def test_status_not_installed_nonzero(self):
        repo = self.init_repo()
        proc = self.deploy("status", repo, check=False)
        self.assertNotEqual(0, proc.returncode)
        self.assertIn("not installed", proc.stdout)

    def test_status_healthy_zero(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        proc = self.deploy("status", repo)
        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("integrity: ok", proc.stdout)
        self.assertIn("currency: current", proc.stdout)
        self.assertIn("dispatcher strategy:", proc.stdout)
        self.assertIn("status: ok", proc.stdout)

    def test_status_update_available(self):
        repo = self.init_repo()
        source_copy = self.copy_source()
        self.run_cmd([sys.executable, str(DEPLOY), "install", str(repo), "--source-root", str(source_copy)])
        shim = source_copy / "hooks" / "pre-push"
        write_bytes(shim, shim.read_bytes() + b"# newer\n")

        proc = self.run_cmd(
            [sys.executable, str(DEPLOY), "status", str(repo), "--source-root", str(source_copy)]
        )

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("UPDATE AVAILABLE", proc.stdout)

    def test_status_broken_integrity_nonzero(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        target = self.payload_dir(repo) / "mechanism.json"
        write_bytes(target, b'{"corrupted":true}\n')

        proc = self.deploy("status", repo, check=False)

        self.assertNotEqual(0, proc.returncode)
        self.assertIn("broken", proc.stderr)

    def test_status_reports_migrated_hooks(self):
        repo = self.init_repo()
        write(self.dispatcher_path(repo), "#!/bin/sh\necho tp\n", executable=True)
        self.deploy("install", repo, "--migrate-existing")

        proc = self.deploy("status", repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertIn("migrated hook: 99-existing (present)", proc.stdout)
        self.assertIn("chain entries (execution order): 10-author-drift-guard, 99-existing", proc.stdout)


class PortabilityTests(DeployTestCase):
    def test_crlf_source_normalized_to_lf(self):
        repo = self.init_repo()
        source_copy = self.copy_source()
        # 把源 shim/dispatcher/chain-entry 改成 CRLF,模拟 Windows 检出
        # (先归一为纯 LF 再 CRLF 化,避免源本身已是 CRLF 时叠加出孤立 CR)
        for rel in ["hooks/pre-push", "hooks/dispatcher", "hooks/chain-entry"]:
            path = source_copy / rel
            data = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            write_bytes(path, data)

        self.run_cmd([sys.executable, str(DEPLOY), "install", str(repo), "--source-root", str(source_copy)])

        installed_shim = (self.payload_dir(repo) / "pre-push").read_bytes()
        self.assertNotIn(b"\r", installed_shim)
        dispatcher = self.dispatcher_path(repo).read_bytes()
        self.assertNotIn(b"\r", dispatcher)
        chain = (self.chain_dir(repo) / "10-author-drift-guard").read_bytes()
        self.assertNotIn(b"\r", chain)

    def test_space_and_cjk_paths(self):
        repo = self.tmp / "空格 路径 repo"
        self.run_cmd(["git", "init", "--initial-branch=main", str(repo)])
        self.git(repo, "config", "user.name", "Laptop User")
        self.git(repo, "config", "user.email", "laptop@example.com")

        proc = self.deploy("install", repo)

        self.assertEqual(0, proc.returncode, proc.stderr)
        self.assertTrue(self.dispatcher_path(repo).exists())
        proc = self.deploy("status", repo)
        self.assertEqual(0, proc.returncode, proc.stderr)
        proc = self.deploy("uninstall", repo)
        self.assertEqual(0, proc.returncode, proc.stderr)

    def test_linked_worktree_installation(self):
        base = self.init_repo("base")
        self.commit_file(base, "f.txt", "x\n", "initial")
        worktree = self.tmp / "linked"
        self.git(base, "worktree", "add", "-b", "linked-test", str(worktree))

        self.deploy("install", worktree)

        # worktree 共享主仓库 hooks 目录
        hooks = self.hooks_dir(worktree)
        self.assertTrue((hooks / "pre-push").exists())
        self.assertTrue((hooks / "author-drift-guard" / "manifest.json").exists())
        proc = self.deploy("uninstall", worktree)
        self.assertEqual(0, proc.returncode, proc.stderr)


class ManifestSchemaTests(DeployTestCase):
    """install manifest 必须符合 schemas/install-manifest-v1.schema.json 的闭集形态。
    项目无 jsonschema 依赖(stdlib-only),按 schema 关键约束做结构化断言。"""

    def load_schema(self):
        return json.loads((ROOT / "schemas" / "install-manifest-v1.schema.json").read_bytes().decode("utf-8-sig"))

    def test_real_manifest_conforms_to_schema_shape(self):
        import re
        schema = self.load_schema()
        repo = self.init_repo()
        write(self.dispatcher_path(repo), "#!/bin/sh\necho tp\n", executable=True)
        self.deploy("install", repo, "--migrate-existing")
        manifest = self.read_manifest(repo)

        # 顶层闭集与必填一致
        self.assertEqual(set(schema["properties"].keys()), set(schema["required"]))
        self.assertEqual(set(schema["required"]), set(manifest.keys()))
        self.assertEqual("author-drift-guard.install-manifest", manifest["manifest_type"])
        self.assertEqual(1, manifest["manifest_version"])
        self.assertEqual("author-drift-guard", manifest["tool"])
        self.assertRegex(manifest["installed_at"], schema["properties"]["installed_at"]["pattern"])

        # source:无本机路径,commit 是 40 位 hex 或 null
        self.assertEqual(set(schema["properties"]["source"]["required"]), set(manifest["source"].keys()))
        if manifest["source"]["commit"] is not None:
            self.assertRegex(manifest["source"]["commit"], r"^[0-9a-f]{40}$")

        # payload_files:全部是 64 位 hex
        for name, digest in manifest["payload_files"].items():
            with self.subTest(file=name):
                self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual({"pre-push", "author_drift_guard.py", "mechanism.json"}, set(manifest["payload_files"].keys()))

        # entry:闭集 + strategy 枚举
        self.assertEqual(
            set(schema["properties"]["entry"]["required"]),
            set(manifest["entry"].keys()),
        )
        self.assertIn(manifest["entry"]["dispatcher_strategy"], ["aggregate", "fail-fast", "unknown"])

        # migrated_hooks:闭集字段,backup 是不含路径分隔的相对文件名
        hook_schema = schema["properties"]["migrated_hooks"]["items"]
        self.assertEqual(1, len(manifest["migrated_hooks"]))
        for record in manifest["migrated_hooks"]:
            self.assertEqual(set(hook_schema["required"]), set(record.keys()))
            self.assertRegex(record["sha256"], r"^[0-9a-f]{64}$")
            self.assertNotIn("/", record["backup"])
            self.assertNotIn("\\", record["backup"])
            self.assertIsInstance(record["was_executable"], bool)


@unittest.skipUnless(os.name == "posix", "POSIX executable-bit semantics")
class PosixExecutableBitTests(DeployTestCase):
    """POSIX 上 git 与 shell exec 都强制 x 位;MSYS 下该语义被模拟,
    Windows 全绿也覆盖不到。CR-0003 CI 首轮 ubuntu 红色签名即 payload
    pre-push 缺 x 位导致 chain entry exec EACCES(预存缺陷,见
    docs/decisions/2026-12-23-cr-0003-ci-workflow-implementation.md §3)。"""

    def assert_executable(self, path):
        mode = os.stat(str(path)).st_mode
        self.assertTrue(mode & 0o111, "not executable: %s (mode %o)" % (path, mode))

    def assert_chain_executable(self, repo):
        self.assert_executable(self.dispatcher_path(repo))
        self.assert_executable(self.chain_dir(repo) / "10-author-drift-guard")
        self.assert_executable(self.payload_dir(repo) / "pre-push")

    def test_install_marks_shell_payload_executable(self):
        repo = self.init_repo()
        self.deploy("install", repo)
        self.assert_chain_executable(repo)

    def test_update_preserves_executable_bits(self):
        repo = self.init_repo()
        source_copy = self.copy_source()
        self.run_cmd([sys.executable, str(DEPLOY), "install", str(repo), "--source-root", str(source_copy)])
        shim = source_copy / "hooks" / "pre-push"
        write_bytes(shim, shim.read_bytes() + b"# v2-line\n")

        self.run_cmd([sys.executable, str(DEPLOY), "update", str(repo), "--source-root", str(source_copy)])

        self.assert_chain_executable(repo)


if __name__ == "__main__":
    unittest.main(verbosity=2)


@unittest.skipUnless(BASH, "bash unavailable")
class StrategyComparisonTests(DeployTestCase):
    """C2-D6 决策证据:同一批场景跑 aggregate 与 fail-fast 两个变体,
    对比行为差异。硬要求(不得吞退出码)两者都必须满足;
    差异点在信息完整性、副作用执行与顺序依赖。"""

    def install_variant(self, repo, strategy):
        self.deploy("install", repo)
        own = self.chain_dir(repo) / "10-author-drift-guard"
        if own.exists():
            own.unlink()
        dispatcher = self.dispatcher_path(repo)
        text = dispatcher.read_bytes().decode("utf-8")
        if strategy != "aggregate":
            write(dispatcher, text.replace("strategy=aggregate", "strategy=" + strategy), executable=True)

    def make_hook(self, repo, name, body):
        write(self.chain_dir(repo) / name, "#!/bin/sh\n" + body, executable=True)

    def scenario_matrix(self, repo):
        """返回场景名 -> (hooks, expected) 的对比矩阵。"""
        return {
            "single-failure-middle": {
                "10-pass": 'echo p1 >> out.txt\n',
                "20-fail": 'echo f >> out.txt\nexit 7\n',
                "30-pass": 'echo p2 >> out.txt\n',
            },
            "first-fails": {
                "10-fail": 'echo f1 >> out.txt\nexit 3\n',
                "20-fail": 'echo f2 >> out.txt\nexit 5\n',
                "30-pass": 'echo p >> out.txt\n',
            },
        }

    def run_matrix(self, strategy):
        results = {}
        for scenario, hooks in self.scenario_matrix(None).items():
            repo = self.init_repo("repo-%s-%s" % (strategy, scenario))
            self.install_variant(repo, strategy)
            for name, body in hooks.items():
                self.make_hook(repo, name, body)
            proc = self.run_dispatcher(repo, input_text="")
            ran = []
            out = repo / "out.txt"
            if out.exists():
                ran = out.read_bytes().decode("utf-8").split()
            results[scenario] = {"rc": proc.returncode, "ran": ran}
        return results

    def test_strategy_comparison_matrix(self):
        aggregate = self.run_matrix("aggregate")
        failfast = self.run_matrix("fail-fast")

        # 硬要求:两者都不得吞退出码(首个非零必须传播)
        for results in [aggregate, failfast]:
            self.assertEqual(7, results["single-failure-middle"]["rc"])
            self.assertEqual(3, results["first-fails"]["rc"])

        # 行为差异(决策证据):
        # aggregate:所有子 hook 都执行——每个守卫都能看到本次 push,审计无缺口
        self.assertEqual(["p1", "f", "p2"], aggregate["single-failure-middle"]["ran"])
        self.assertEqual(["f1", "f2", "p"], aggregate["first-fails"]["ran"])
        # fail-fast:首个失败后链中止——靠后的守卫看不到这次 push,
        # 用户修好第一个问题再推才暴露第二个,反馈串行化且依赖链序
        self.assertEqual(["p1", "f"], failfast["single-failure-middle"]["ran"])
        self.assertEqual(["f1"], failfast["first-fails"]["ran"])

        # 把对比结果落到临时文件,供决策记录引用
        print("C2-D6 comparison: aggregate=%s fail-fast=%s" % (aggregate, failfast))
