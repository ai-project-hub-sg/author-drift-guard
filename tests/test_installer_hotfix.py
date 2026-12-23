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
        self.assertFalse((repo / ".git" / "hooks" / "author_drift_guard.py").exists())
        self.assertIn("未覆盖", decode(proc.stderr))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_force_backs_up_unknown_pre_push_instead_of_deleting_it(self):
        repo = self.init_repo()
        hooks = repo / ".git" / "hooks"
        hook = hooks / "pre-push"
        hook.write_text("unknown-hook\n", encoding="utf-8")

        proc = self.run_sh("-f", "-r", posixish(repo))

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        self.assertNotEqual("unknown-hook\n", hook.read_text(encoding="utf-8"))
        backups = list(hooks.glob("pre-push.author-drift-guard-backup-*"))
        self.assertEqual(1, len(backups))
        self.assertEqual("unknown-hook\n", backups[0].read_text(encoding="utf-8"))

    @unittest.skipUnless(BASH, "bash unavailable")
    def test_sh_success_installs_complete_payload(self):
        repo = self.init_repo()

        proc = self.run_sh("-r", posixish(repo))

        self.assertEqual(0, proc.returncode, decode(proc.stderr))
        hooks = repo / ".git" / "hooks"
        for name in ["pre-push", "author_drift_guard.py", "mechanism.json"]:
            with self.subTest(payload=name):
                self.assertTrue((hooks / name).exists(), name)
        self.assertEqual((ROOT / "hooks" / "pre-push").read_bytes(), (hooks / "pre-push").read_bytes())
        self.assertEqual((ROOT / "mechanism.json").read_bytes(), (hooks / "mechanism.json").read_bytes())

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
        self.assertTrue((hooks_dir / "author_drift_guard.py").exists())
        self.assertTrue((hooks_dir / "mechanism.json").exists())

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
        for name in ["pre-push", "author_drift_guard.py", "mechanism.json"]:
            with self.subTest(payload=name):
                self.assertTrue((hooks / name).exists(), name)

    @unittest.skipUnless(POWERSHELL and os.name == "nt", "Windows PowerShell unavailable")
    def test_ps_unknown_pre_push_is_not_overwritten(self):
        repo = self.init_repo()
        hook = repo / ".git" / "hooks" / "pre-push"
        hook.write_text("unknown-hook\n", encoding="utf-8")

        proc = self.run_ps("-Repo", str(repo))

        self.assertNotEqual(0, proc.returncode)
        self.assertEqual("unknown-hook\n", hook.read_text(encoding="utf-8"))
        self.assertFalse((repo / ".git" / "hooks" / "author_drift_guard.py").exists())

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
