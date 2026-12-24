#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Behavior tests for the Markdown lifecycle checker."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_markdown_lifecycle.py"

spec = importlib.util.spec_from_file_location("check_markdown_lifecycle", str(CHECKER))
mlc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mlc)


CONFIG = {
    "version": 1,
    "live": ["README.md", "live/**/*.md"],
    "frozen_evidence": ["frozen/**/*.md"],
    "versioned_artifacts": ["versioned/**/*.md"],
}


def config_text(config=None):
    return json.dumps(config or CONFIG, indent=2, sort_keys=True) + "\n"


class RepoHarness:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.empty_gitconfig = self.path.parent / "empty-gitconfig"
        self.empty_gitconfig.write_text("", encoding="utf-8")
        self.home = self.path.parent / "home"
        self.home.mkdir(exist_ok=True)
        self.env = os.environ.copy()
        self.env.update(
            {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": str(self.empty_gitconfig),
                "HOME": str(self.home),
                "USERPROFILE": str(self.home),
            }
        )
        for key in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
            self.env.pop(key, None)

    def git(self, *args, check=True):
        proc = subprocess.run(
            ["git"] + [str(arg) for arg in args],
            cwd=str(self.path),
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if check and proc.returncode != 0:
            raise AssertionError(
                "git %s failed: %s" % (" ".join(args), proc.stderr.decode("utf-8", "replace"))
            )
        return proc

    def write(self, rel, text):
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(str(path), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def write_bytes(self, rel, data):
        path = self.path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def commit_all(self, message):
        self.git("add", ".")
        self.git("commit", "-qm", message)

    def head(self):
        return self.git("rev-parse", "HEAD").stdout.decode("ascii").strip()

    def run_checker(self, *args):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--repo", str(self.path)] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )


def make_repo(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    repo = RepoHarness(path)
    repo.git("init", "-q", "-b", "main")
    repo.git("config", "user.name", "Test User")
    repo.git("config", "user.email", "test@example.com")
    repo.write("governance/document-lifecycle.json", config_text())
    repo.write("README.md", "# fixture\n")
    repo.commit_all("initial")
    return repo


class ConfigAndPathTests(unittest.TestCase):
    def test_config_schema_rejects_invalid_shapes(self):
        valid = config_text().encode("utf-8")
        mlc.parse_lifecycle_config_bytes(valid)

        duplicate = (
            '{"version":1,"version":1,"live":[],"frozen_evidence":[],"versioned_artifacts":[]}'
        ).encode("utf-8")
        unknown = json.loads(config_text())
        unknown["extra"] = []
        empty_glob = json.loads(config_text())
        empty_glob["live"] = [""]
        bool_version = json.loads(config_text())
        bool_version["version"] = True
        wrong_version = json.loads(config_text())
        wrong_version["version"] = 2
        missing = json.loads(config_text())
        del missing["live"]
        non_markdown = json.loads(config_text())
        non_markdown["live"] = ["scripts/**/*.py"]

        for label, obj in [
            ("invalid JSON", b"{not-json"),
            ("duplicate fields", duplicate),
            ("unknown field", config_text(unknown).encode("utf-8")),
            ("missing field", config_text(missing).encode("utf-8")),
            ("empty glob", config_text(empty_glob).encode("utf-8")),
            ("boolean version", config_text(bool_version).encode("utf-8")),
            ("wrong version", config_text(wrong_version).encode("utf-8")),
            ("non-Markdown glob", config_text(non_markdown).encode("utf-8")),
        ]:
            with self.subTest(label=label):
                with self.assertRaises(mlc.ConfigError):
                    mlc.parse_lifecycle_config_bytes(obj)

    def test_double_star_matches_zero_or_more_directory_levels(self):
        config = mlc.parse_lifecycle_config_bytes(config_text().encode("utf-8"))
        self.assertEqual(["live"], mlc.lifecycle_hits(config, "README.md"))
        self.assertEqual(["live"], mlc.lifecycle_hits(config, "live/a.md"))
        self.assertEqual(["live"], mlc.lifecycle_hits(config, "live/nested/a.md"))
        self.assertEqual(["frozen_evidence"], mlc.lifecycle_hits(config, "frozen/a.md"))
        self.assertEqual(["versioned_artifacts"], mlc.lifecycle_hits(config, "versioned/deep/a.md"))

    def test_overlapping_classification_is_fail_closed(self):
        overlapping = json.loads(config_text())
        overlapping["frozen_evidence"] = ["live/**/*.md"]
        config = mlc.parse_lifecycle_config_bytes(config_text(overlapping).encode("utf-8"))
        classification, issues = mlc.classify_markdown_paths(config, ["live/a.md"])
        self.assertEqual({}, classification)
        self.assertIn("overlapping", issues[0])

    def test_link_target_contract_is_portable_and_case_exact(self):
        tracked = {
            "README.md",
            "docs/guides/example.md",
            "docs/interfaces/mechanism.md",
        }

        def resolve(source, target):
            action, value = mlc.normalize_link_target(source, target)
            exists = action == "ok" and mlc.tracked_target_exists(value, tracked)
            return action, value, exists

        self.assertEqual(("ok", "docs/interfaces/mechanism.md", True), resolve("docs/guides/example.md", "../interfaces/mechanism.md#anchor"))
        self.assertEqual(("ok", "docs/interfaces", True), resolve("docs/guides/example.md", "../interfaces"))
        self.assertEqual(("ok", "docs/Interfaces", False), resolve("docs/guides/example.md", "../Interfaces"))
        self.assertEqual(("ok", "docs/interfaces/Mechanism.md", False), resolve("docs/guides/example.md", "../interfaces/Mechanism.md"))
        self.assertEqual(("ok", "Docs/interfaces/mechanism.md", False), resolve("docs/guides/example.md", "../../Docs/interfaces/mechanism.md"))
        self.assertEqual(("skip", "", False), resolve("docs/guides/example.md", "https://example.test/x"))
        self.assertEqual(("skip", "", False), resolve("docs/guides/example.md", "mailto:someone@example.test"))
        self.assertEqual(("skip", "", False), resolve("docs/guides/example.md", "#local-anchor"))
        self.assertEqual("error", resolve("docs/guides/example.md", "/docs/interfaces/mechanism.md")[0])
        self.assertEqual("error", resolve("docs/guides/example.md", "//server/share/file.md")[0])
        self.assertEqual("error", resolve("docs/guides/example.md", "C:/temp/file.md")[0])
        self.assertEqual("error", resolve("docs/guides/example.md", "../../../outside.md")[0])
        self.assertEqual("error", resolve("docs/guides/example.md", "..\\outside.md")[0])

    def test_name_status_parser_preserves_typechange_for_fail_closed_handling(self):
        changed = mlc.parse_name_status_z(b"T\0frozen/a.md\0")
        self.assertEqual(1, len(changed))
        self.assertEqual("T", changed[0].status)
        self.assertEqual("frozen/a.md", changed[0].path)

    def test_scanner_ignores_fenced_blocks_and_supports_inline_titles(self):
        tracked = {"live/target.md", "live/target file.md"}
        lines = [
            "[ok](target.md)",
            "```",
            "[ignored](missing.md)",
            "```",
            '[titled](target.md "title")',
            "[spaced](<target file.md>)",
        ]
        outside, balanced = mlc.fence_line_states(lines)
        self.assertTrue(balanced)
        issues = mlc.scan_link_lines("live/doc.md", lines, outside, range(1, len(lines) + 1), tracked)
        self.assertEqual([], issues)


class WorkflowContractTests(unittest.TestCase):
    def test_ci_workflow_invokes_freeze_gate_explicitly(self):
        workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_bytes().decode("utf-8")
        self.assertIn("fetch-depth: 0", workflow)
        self.assertIn("Check freeze-time markdown links", workflow)
        self.assertIn("python scripts/check_markdown_lifecycle.py freeze --base", workflow)
        self.assertIn("python scripts/check_markdown_lifecycle.py freeze --initial-commit", workflow)
        self.assertIn("freeze-time baseline missing", workflow)
        self.assertIn("zero40=", workflow)
        self.assertIn("zero64=", workflow)


class SteadyStateFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mlc-steady-"))

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def test_steady_checks_live_only_and_uses_git_tracking(self):
        repo = make_repo(self.tmp / "repo")
        repo.write(".gitignore", "ignored/\n")
        repo.write("ignored/bad.md", "[bad](missing.md)\n")
        repo.write("frozen/bad.md", "[bad](missing.md)\n")
        repo.write("versioned/bad.md", "[bad](missing.md)\n")
        repo.write("live/bad.md", "[bad](missing.md)\n")
        repo.commit_all("add lifecycle sample files")
        repo.write("untracked/bad.md", "[bad](missing.md)\n")

        issues = mlc.check_steady(repo.path).issues
        joined = "\n".join(issues)
        self.assertIn("live/bad.md", joined)
        self.assertNotIn("frozen/bad.md", joined)
        self.assertNotIn("versioned/bad.md", joined)
        self.assertNotIn("ignored/bad.md", joined)
        self.assertNotIn("untracked/bad.md", joined)

    def test_steady_rejects_missing_lifecycle_config(self):
        repo = make_repo(self.tmp / "repo")
        (repo.path / "governance" / "document-lifecycle.json").unlink()
        issues = mlc.check_steady(repo.path).issues
        self.assertTrue(any("missing or unreadable" in issue for issue in issues), issues)

    def test_steady_rejects_unclassified_markdown(self):
        repo = make_repo(self.tmp / "repo")
        repo.write("misc/new.md", "# new\n")
        repo.commit_all("add unclassified markdown")
        issues = mlc.check_steady(repo.path).issues
        self.assertTrue(any("misc/new.md" in issue and "not classified" in issue for issue in issues), issues)

    def test_steady_rejects_invalid_utf8_and_unbalanced_fence(self):
        repo = make_repo(self.tmp / "repo")
        repo.write_bytes("live/invalid.md", b"\xff\xfe\x00")
        repo.write_bytes("live/nul-byte.md", b"# x\n\x00\n")
        repo.write("live/unbalanced.md", "# x\n\n```markdown\nunclosed\n")
        repo.commit_all("add invalid markdown")
        joined = "\n".join(mlc.check_steady(repo.path).issues)
        self.assertIn("live/invalid.md", joined)
        self.assertIn("not valid UTF-8", joined)
        self.assertIn("live/nul-byte.md", joined)
        self.assertIn("NUL bytes", joined)
        self.assertIn("live/unbalanced.md", joined)
        self.assertIn("unbalanced fenced code block", joined)


class FreezeGateFixtureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mlc-freeze-"))

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def test_freeze_requires_explicit_baseline_and_initial_skip_is_visible(self):
        repo = make_repo(self.tmp / "repo")

        missing = repo.run_checker("freeze")
        self.assertEqual(2, missing.returncode)
        self.assertIn(b"pass --base or explicitly pass --initial-commit", missing.stderr)

        empty = repo.run_checker("freeze", "--base", "")
        self.assertEqual(1, empty.returncode)
        self.assertIn(b"baseline revision is missing or empty", empty.stderr)

        invalid = repo.run_checker("freeze", "--base", "does-not-exist")
        self.assertEqual(1, invalid.returncode)
        self.assertIn(b"git rev-parse baseline failed", invalid.stderr)

        skipped = repo.run_checker("freeze", "--initial-commit")
        self.assertEqual(0, skipped.returncode, skipped.stderr.decode("utf-8", "replace"))
        self.assertIn(b"SKIPPED", skipped.stdout)
        self.assertIn(b"initial commit", skipped.stdout)

    def test_freeze_added_files_are_fully_checked(self):
        repo = make_repo(self.tmp / "repo")
        repo.write("frozen/target.md", "target\n")
        repo.commit_all("add target")
        base = repo.head()

        repo.write("frozen/good.md", "[ok](target.md)\n")
        repo.commit_all("add good frozen file")
        good = repo.run_checker("freeze", "--base", base)
        self.assertEqual(0, good.returncode, good.stderr.decode("utf-8", "replace"))

        base = repo.head()
        repo.write("frozen/bad.md", "[bad](missing.md)\n")
        repo.commit_all("add bad frozen file")
        bad = repo.run_checker("freeze", "--base", base)
        self.assertEqual(1, bad.returncode)
        self.assertIn(b"frozen/bad.md:1", bad.stderr)
        self.assertIn(b"missing git-tracked target", bad.stderr)

    def test_freeze_modified_files_check_only_added_postimage_lines(self):
        repo = make_repo(self.tmp / "repo")
        repo.write(
            "frozen/redaction.md",
            "# sample\n\n[old](missing-old.md)\n\nordinary text\n",
        )
        repo.commit_all("historical frozen file")
        base = repo.head()

        repo.write(
            "frozen/redaction.md",
            "# sample\n\n[old](missing-old.md)\n\nordinary text redacted\n",
        )
        repo.commit_all("redact one line")
        redaction = repo.run_checker("freeze", "--base", base)
        self.assertEqual(0, redaction.returncode, redaction.stderr.decode("utf-8", "replace"))

        base = repo.head()
        repo.write(
            "frozen/redaction.md",
            "# sample\n\n[old](missing-old.md)\n\nordinary text redacted\n\n[new](missing-new.md)\n",
        )
        repo.commit_all("add new bad link")
        added = repo.run_checker("freeze", "--base", base)
        self.assertEqual(1, added.returncode)
        self.assertIn(b"missing-new.md", added.stderr)
        self.assertNotIn(b"missing-old.md", added.stderr)

    def test_freeze_renamed_files_are_fully_checked(self):
        repo = make_repo(self.tmp / "repo")
        repo.write("frozen/old.md", "[old](missing-old.md)\n")
        repo.commit_all("historical frozen file")
        base = repo.head()

        repo.git("mv", "frozen/old.md", "frozen/new.md")
        repo.git("commit", "-qm", "rename frozen file")
        renamed = repo.run_checker("freeze", "--base", base)
        self.assertEqual(1, renamed.returncode)
        self.assertIn(b"frozen/new.md:1", renamed.stderr)
        self.assertIn(b"missing-old.md", renamed.stderr)

    def test_freeze_fails_closed_without_a_merge_base(self):
        repo = make_repo(self.tmp / "repo")
        base = repo.head()
        repo.git("checkout", "-q", "--orphan", "unrelated")
        repo.git("rm", "-rf", ".")
        repo.write("governance/document-lifecycle.json", config_text())
        repo.write("README.md", "# unrelated fixture\n")
        repo.commit_all("unrelated root commit")

        result = repo.run_checker("freeze", "--base", base)
        self.assertEqual(1, result.returncode)
        self.assertIn(b"no merge base exists", result.stderr)

    def test_freeze_ignores_added_links_inside_fences(self):
        repo = make_repo(self.tmp / "repo")
        repo.write("frozen/sample.md", "# sample\n")
        repo.commit_all("historical frozen file")
        base = repo.head()

        repo.write(
            "frozen/sample.md",
            "# sample\n\n```markdown\n[inside](missing-inside.md)\n```\n",
        )
        repo.commit_all("add fenced example")
        fenced = repo.run_checker("freeze", "--base", base)
        self.assertEqual(0, fenced.returncode, fenced.stderr.decode("utf-8", "replace"))

        base = repo.head()
        repo.write(
            "frozen/sample.md",
            "# sample\n\n```markdown\n[inside](missing-inside.md)\n```\n\n[outside](missing-outside.md)\n",
        )
        repo.commit_all("add outside bad link")
        outside = repo.run_checker("freeze", "--base", base)
        self.assertEqual(1, outside.returncode)
        self.assertIn(b"missing-outside.md", outside.stderr)
        self.assertNotIn(b"missing-inside.md", outside.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
