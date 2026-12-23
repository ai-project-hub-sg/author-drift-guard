#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Installer safety hotfix tests.

These tests run the real installers with fake HOME/APPDATA locations and
throwaway repositories. They must never touch the developer's real skill
mounts or repository hooks.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which("bash")
POWERSHELL = shutil.which("powershell") or shutil.which("powershell.exe")


def posixish(path):
    return str(path).replace("\\", "/")


def msys_path(path):
    text = posixish(path)
    if os.name == "nt" and len(text) >= 3 and text[1] == ":" and text[2] == "/":
        return "/" + text[0].lower() + text[2:]
    return text


def decode(data):
    return data.decode("utf-8", "replace")


def repo_skill_names():
    root = ROOT / "skill"
    return sorted(d.name for d in root.iterdir() if d.is_dir() and (d / "SKILL.md").is_file())


def skill_libs(home, appdata):
    return [
        home / ".agents" / "skills",
        appdata / "devin" / "skills",
        home / ".codex" / "skills",
        home / ".claude" / "skills",
    ]


class InstallerHotfixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="adg-installer-test-"))
        self.home = self.tmp / "home"
        self.appdata = self.tmp / "appdata"
        self.home.mkdir()
        self.appdata.mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def env(self, extra=None):
        env = os.environ.copy()
        env["USERPROFILE"] = str(self.home)
        env["HOME"] = str(self.home)
        env["APPDATA"] = str(self.appdata)
        if extra:
            env.update(extra)
        return env

    def run_sh(self, *args, env_extra=None):
        return subprocess.run(
            [BASH, str(ROOT / "install.sh")] + list(args),
            cwd=str(ROOT),
            env=self.env(env_extra),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def run_ps(self, *args, env_extra=None, script=None):
        script = Path(script) if script else ROOT / "install.ps1"
        return subprocess.run(
            [
                POWERSHELL,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(script),
            ] + list(args),
            cwd=str(script.parent),
            env=self.env(env_extra),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    def git(self, repo, *args):
        return subprocess.run(
            ["git", "-C", str(repo)] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )

    def init_repo(self, name="repo"):
        repo = self.tmp / name
        repo.mkdir()
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
        return repo

    def skill_target(self, home_key=True):
        base = self.home if home_key else self.appdata
        if home_key:
            return base / ".agents" / "skills" / "author-drift-guard"
        return base / "devin" / "skills" / "author-drift-guard"

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_install_refuses_real_skill_directory_without_deleting_it(self):
        target = self.skill_target()
        target.mkdir(parents=True)
        keep = target / "keep.txt"
        keep.write_text("important", encoding="utf-8")

        proc = self.run_sh()

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(keep.exists())
        self.assertIn("未删除".encode("utf-8").decode("utf-8"), decode(proc.stderr))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_uninstall_removes_links_but_not_real_directories(self):
        proc_install = self.run_sh()
        self.assertEqual(0, proc_install.returncode, decode(proc_install.stderr))
        devin_target = self.skill_target(home_key=False)
        self.assertTrue(devin_target.is_symlink() or devin_target.exists())

        real = self.skill_target()
        if os.path.lexists(real):
            try:
                real.unlink()
            except OSError:
                shutil.rmtree(real)
        real.mkdir(parents=True)
        keep = real / "keep.txt"
        keep.write_text("important", encoding="utf-8")

        proc = self.run_sh("-u")

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(keep.exists())
        self.assertIn("removed link", decode(proc.stdout))
        self.assertIn("无法证明归属", decode(proc.stderr))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_unknown_pre_push_is_not_overwritten(self):
        repo = self.init_repo()
        hook = repo / ".git" / "hooks" / "pre-push"
        hook.write_text("unknown-hook\n", encoding="utf-8")

        proc = self.run_sh("-r", posixish(repo))

        self.assertNotEqual(0, proc.returncode)
        self.assertEqual("unknown-hook\n", hook.read_text(encoding="utf-8"))
        self.assertFalse((repo / ".git" / "hooks" / "author-drift-guard").exists())
        self.assertIn("拒绝覆盖", decode(proc.stderr))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_force_still_refuses_unknown_pre_push(self):
        # CR-0002 C2-D4:迁移第三方 hook 必须显式 --migrate-existing;
        # force 只解决归属明确的冲突,不能把第三方 hook 备份出局（否则它会静默失效）。
        repo = self.init_repo()
        hooks = repo / ".git" / "hooks"
        hook = hooks / "pre-push"
        hook.write_text("unknown-hook\n", encoding="utf-8")

        proc = self.run_sh("-f", "-r", posixish(repo))

        self.assertNotEqual(0, proc.returncode)
        self.assertEqual("unknown-hook\n", hook.read_text(encoding="utf-8"))
        self.assertFalse((hooks / "pre-push.d").exists())

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_success_installs_complete_payload(self):
        repo = self.init_repo()

        proc = self.run_sh("-r", posixish(repo))

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        hooks = repo / ".git" / "hooks"
        self.assertTrue((hooks / "pre-push").exists())
        self.assertIn("dispatcher", (hooks / "pre-push").read_text(encoding="utf-8"))
        payload = hooks / "author-drift-guard"
        for name in ["pre-push", "author_drift_guard.py", "mechanism.json", "manifest.json"]:
            with self.subTest(payload=name):
                self.assertTrue((payload / name).exists(), name)
        self.assertTrue((hooks / "pre-push.d" / "10-author-drift-guard").exists())

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_missing_python_refuses_hook_install(self):
        repo = self.init_repo()
        fakebin = self.tmp / "fakebin"
        fakebin.mkdir()
        for name in ["python3", "python", "py"]:
            script = fakebin / name
            script.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            script.chmod(0o755)
        env_extra = {"PATH": msys_path(fakebin) + ":" + os.environ.get("PATH", "")}

        proc = self.run_sh("-r", posixish(repo), env_extra=env_extra)

        self.assertNotEqual(0, proc.returncode)
        self.assertFalse((repo / ".git" / "hooks" / "pre-push").exists())
        self.assertIn("Python", decode(proc.stderr))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_uses_git_resolved_hooks_path_for_linked_worktree(self):
        base = self.init_repo("base")
        self.git(base, "config", "user.name", "Installer Test")
        self.git(base, "config", "user.email", "installer@example.com")
        (base / "f.txt").write_text("x\n", encoding="utf-8")
        self.git(base, "add", "f.txt")
        self.git(base, "commit", "-q", "-m", "initial")
        worktree = self.tmp / "linked"
        self.git(base, "worktree", "add", "-q", "-b", "linked-test", str(worktree))
        hooks_path_text = self.git(worktree, "rev-parse", "--git-path", "hooks").stdout.decode().strip()
        hooks_dir = Path(hooks_path_text)
        if not hooks_dir.is_absolute():
            hooks_dir = worktree / hooks_dir

        proc = self.run_sh("-r", posixish(worktree))

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertTrue((hooks_dir / "pre-push").exists())
        self.assertTrue((hooks_dir / "author-drift-guard" / "author_drift_guard.py").exists())
        self.assertTrue((hooks_dir / "author-drift-guard" / "mechanism.json").exists())
        self.assertTrue((hooks_dir / "pre-push.d" / "10-author-drift-guard").exists())

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_uninstall_removes_exact_legacy_payload_copy(self):
        target = self.skill_target()
        shutil.copytree(ROOT / "skill" / "author-drift-guard", target)

        proc = self.run_sh("-u")

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertFalse(target.exists())
        self.assertIn("exact legacy payload copy", decode(proc.stdout))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_uninstall_refuses_foreign_link(self):
        target = self.skill_target()
        foreign = self.tmp / "foreign-skill"
        foreign.mkdir()
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(foreign)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        else:
            os.symlink(str(foreign), str(target))

        proc = self.run_sh("-u")

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(os.path.lexists(target))
        self.assertIn("链接目标不是当前技能目录", decode(proc.stderr))

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_uninstall_removes_exact_legacy_payload_copy(self):
        target = self.skill_target()
        shutil.copytree(ROOT / "skill" / "author-drift-guard", target)

        proc = self.run_ps("-Uninstall")

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertFalse(target.exists())

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_success_installs_complete_payload(self):
        repo = self.init_repo()

        proc = self.run_ps("-Repo", str(repo))

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        hooks = repo / ".git" / "hooks"
        payload = hooks / "author-drift-guard"
        for name in ["pre-push", "author_drift_guard.py", "mechanism.json", "manifest.json"]:
            with self.subTest(payload=name):
                self.assertTrue((payload / name).exists(), name)
        self.assertIn("dispatcher", (hooks / "pre-push").read_text(encoding="utf-8"))
        self.assertTrue((hooks / "pre-push.d" / "10-author-drift-guard").exists())

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_unknown_pre_push_is_not_overwritten(self):
        repo = self.init_repo()
        hook = repo / ".git" / "hooks" / "pre-push"
        hook.write_text("unknown-hook\n", encoding="utf-8")

        proc = self.run_ps("-Repo", str(repo))

        self.assertNotEqual(0, proc.returncode)
        self.assertEqual("unknown-hook\n", hook.read_text(encoding="utf-8"))
        self.assertFalse((repo / ".git" / "hooks" / "author-drift-guard").exists())

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_uninstall_removes_own_junction_without_deleting_skill_payload(self):
        fake_project = self.tmp / "fake-project"
        fake_skill = fake_project / "skill" / "author-drift-guard"
        fake_skill.mkdir(parents=True)
        shutil.copy2(ROOT / "install.ps1", fake_project / "install.ps1")
        shutil.copytree(ROOT / "skill" / "author-drift-guard", fake_skill, dirs_exist_ok=True)
        payload_sentinel = fake_skill / "SKILL.md"
        self.assertTrue(payload_sentinel.exists())

        install = self.run_ps(script=fake_project / "install.ps1")
        self.assertEqual(0, install.returncode, decode(install.stderr) + decode(install.stdout))
        target = self.skill_target()
        self.assertTrue(target.exists())

        uninstall = self.run_ps("-Uninstall", script=fake_project / "install.ps1")

        self.assertEqual(0, uninstall.returncode, decode(uninstall.stderr) + decode(uninstall.stdout))
        self.assertFalse(os.path.lexists(target))
        self.assertTrue(payload_sentinel.exists(), "junction removal must not delete the skill payload target")

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_uninstall_does_not_delete_real_skill_directory(self):
        target = self.skill_target()
        target.mkdir(parents=True)
        keep = target / "keep.txt"
        keep.write_text("important", encoding="utf-8")

        proc = self.run_ps("-Uninstall")

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(keep.exists())

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_hook_lifecycle_status_update_uninstall(self):
        repo = self.init_repo()

        proc = self.run_sh("-r", posixish(repo), "--status")
        self.assertNotEqual(0, proc.returncode)
        self.assertIn("not installed", decode(proc.stdout))

        self.assertEqual(0, self.run_sh("-r", posixish(repo)).returncode)

        proc = self.run_sh("-r", posixish(repo), "--status")
        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertIn("status: ok", decode(proc.stdout))

        proc = self.run_sh("-r", posixish(repo), "--update")
        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertIn("already current", decode(proc.stdout))

        proc = self.run_sh("-r", posixish(repo), "-u")
        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        hooks = repo / ".git" / "hooks"
        self.assertFalse((hooks / "pre-push").exists())
        self.assertFalse((hooks / "author-drift-guard").exists())

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_migrate_existing_wiring(self):
        repo = self.init_repo()
        hook = repo / ".git" / "hooks" / "pre-push"
        hook.write_text("#!/bin/sh\necho tp\n", encoding="utf-8")

        proc = self.run_sh("-r", posixish(repo), "--migrate-existing")

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertTrue((repo / ".git" / "hooks" / "pre-push.d" / "99-existing").exists())

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_hook_lifecycle_status_update_uninstall(self):
        repo = self.init_repo()

        proc = self.run_ps("-Repo", str(repo), "-Status")
        self.assertNotEqual(0, proc.returncode)

        self.assertEqual(0, self.run_ps("-Repo", str(repo)).returncode)

        proc = self.run_ps("-Repo", str(repo), "-Status")
        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        self.assertIn("status: ok", decode(proc.stdout))

        proc = self.run_ps("-Repo", str(repo), "-Update")
        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        self.assertIn("already current", decode(proc.stdout))

        proc = self.run_ps("-Repo", str(repo), "-Uninstall")
        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        hooks = repo / ".git" / "hooks"
        self.assertFalse((hooks / "pre-push").exists())
        self.assertFalse((hooks / "author-drift-guard").exists())

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_migrate_existing_wiring(self):
        repo = self.init_repo()
        hook = repo / ".git" / "hooks" / "pre-push"
        hook.write_text("#!/bin/sh\necho tp\n", encoding="utf-8")

        proc = self.run_ps("-Repo", str(repo), "-MigrateExisting")

        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        self.assertTrue((repo / ".git" / "hooks" / "pre-push.d" / "99-existing").exists())


    def assert_all_skills_mounted(self):
        names = repo_skill_names()
        self.assertGreaterEqual(len(names), 2, "repo should carry multiple skills for this test to be meaningful")
        for lib in skill_libs(self.home, self.appdata):
            for n in names:
                with self.subTest(lib=str(lib), skill=n):
                    self.assertTrue((lib / n).exists(), "%s/%s missing" % (lib, n))

    def assert_no_skills_mounted(self):
        for lib in skill_libs(self.home, self.appdata):
            for n in repo_skill_names():
                self.assertFalse(os.path.lexists(lib / n), "%s/%s still present" % (lib, n))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_install_mounts_every_repo_skill(self):
        proc = self.run_sh()
        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assert_all_skills_mounted()

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_uninstall_removes_every_skill_link(self):
        install = self.run_sh()
        self.assertEqual(0, install.returncode, decode(install.stderr))
        proc = self.run_sh("-u")
        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        self.assert_no_skills_mounted()

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_conflict_in_one_skill_does_not_block_others(self):
        blocker = self.home / ".agents" / "skills" / "author-drift-guard"
        blocker.mkdir(parents=True)
        keep = blocker / "keep.txt"
        keep.write_text("important", encoding="utf-8")

        proc = self.run_sh()

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(keep.exists())
        others = [n for n in repo_skill_names() if n != "author-drift-guard"]
        self.assertTrue(others)
        for n in others:
            self.assertTrue((self.home / ".agents" / "skills" / n).exists(), n)

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_install_mounts_every_repo_skill(self):
        proc = self.run_ps()
        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        self.assert_all_skills_mounted()

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_uninstall_removes_every_skill_link(self):
        install = self.run_ps()
        self.assertEqual(0, install.returncode, decode(install.stderr) + decode(install.stdout))
        proc = self.run_ps("-Uninstall")
        self.assertEqual(0, proc.returncode, decode(proc.stderr) + decode(proc.stdout))
        self.assert_no_skills_mounted()

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_conflict_in_one_skill_does_not_block_others(self):
        blocker = self.home / ".agents" / "skills" / "author-drift-guard"
        blocker.mkdir(parents=True)
        keep = blocker / "keep.txt"
        keep.write_text("important", encoding="utf-8")

        proc = self.run_ps()

        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(keep.exists())
        others = [n for n in repo_skill_names() if n != "author-drift-guard"]
        self.assertTrue(others)
        for n in others:
            self.assertTrue((self.home / ".agents" / "skills" / n).exists(), n)


if __name__ == "__main__":
    unittest.main(verbosity=2)
