#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Baseline-focused conformance tests."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_author_drift_guard import GuardTestCase, adg, write


class BaselineConformanceTests(GuardTestCase):
    def write_push_reflog(self, repo, ref, entries):
        path = repo / ".git" / "logs" / ref
        lines = []
        for old, new, timestamp in entries:
            lines.append(
                "%s %s Reflog Writer <reflog@example.com> %d +0000\tupdate by push\n" % (old, new, timestamp)
            )
        write(path, "".join(lines))

    def write_desktop_roster(self, repo):
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )

    def test_baseline_uses_tip_author_not_reflog_identity_line(self):
        repo = self.init_repo()
        commit = self.commit_file(repo, "f.txt", "one\n", "one")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", commit)
        self.write_push_reflog(repo, "refs/remotes/origin/main", [(zero, commit, 1700000100)])

        available, authors = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(available)
        self.assertEqual({"Laptop User <laptop@example.com>"}, authors)

    def test_baseline_invalid_or_deleted_tip_rolls_back_to_earlier_valid_group(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Desktop User", "desktop@example.com"),
        )
        missing = "f" * 40
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", second)
        self.write_push_reflog(
            repo,
            "refs/remotes/origin/main",
            [(zero, first, 1700000100), (first, second, 1700000200), (second, missing, 1700000300), (missing, zero, 1700000400)],
        )

        available, authors = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(available)
        self.assertEqual({"Desktop User <desktop@example.com>"}, authors)

    def test_baseline_multi_ref_same_timestamp_group_forms_author_set(self):
        repo = self.init_repo()
        laptop_commit = self.commit_file(repo, "a.txt", "a\n", "a")
        desktop_commit = self.commit_file(
            repo,
            "b.txt",
            "b\n",
            "b",
            author=("Desktop User", "desktop@example.com"),
        )
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/a", laptop_commit)
        self.git(repo, "update-ref", "refs/remotes/origin/b", desktop_commit)
        self.write_push_reflog(repo, "refs/remotes/origin/a", [(zero, laptop_commit, 1700000200)])
        self.write_push_reflog(repo, "refs/remotes/origin/b", [(zero, desktop_commit, 1700000200)])

        available, authors = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(available)
        self.assertEqual(
            {"Laptop User <laptop@example.com>", "Desktop User <desktop@example.com>"},
            authors,
        )

    def test_non_push_reflog_entries_do_not_update_baseline(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Desktop User", "desktop@example.com"),
        )
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", second)
        path = repo / ".git" / "logs" / "refs" / "remotes" / "origin" / "main"
        write(
            path,
            "%s %s Writer <w@example.com> 1700000100 +0000\tupdate by push\n"
            "%s %s Writer <w@example.com> 1700000200 +0000\tfetch origin main:fast-forward\n"
            % (zero, first, first, second),
        )

        available, authors = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(available)
        self.assertEqual({"Laptop User <laptop@example.com>"}, authors)

    def test_multi_remote_baselines_are_isolated(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        self.write_desktop_roster(repo)
        upstream = self.init_remote("upstream.git")
        self.git(repo, "remote", "add", "upstream", upstream.as_posix())
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Desktop User", "desktop@example.com"),
        )
        self.git(repo, "push", "--no-verify", "upstream", "main")
        third = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\nthree\n",
            "three",
            author=("Desktop User", "desktop@example.com"),
        )

        origin_proc = self.run_core_scan(repo, self.scan_input(third, second), remote="origin")
        origin_payload = self.scan_json(origin_proc)
        self.assertEqual(2, origin_proc.returncode)
        self.assertEqual(0, origin_payload["finding_counts"]["outside_roster"])
        self.assertEqual(1, origin_payload["finding_counts"]["baseline_mismatch"])

        upstream_proc = self.run_core_scan(repo, self.scan_input(third, second), remote="upstream")
        upstream_payload = self.scan_json(upstream_proc)
        self.assertEqual(0, upstream_proc.returncode, upstream_proc.stdout + upstream_proc.stderr)
        self.assertTrue(upstream_payload["baseline_available"])
        self.assertEqual(0, upstream_payload["finding_counts"]["baseline_mismatch"])
        self.assertEqual(first, self.git(repo, "rev-parse", "origin/main").stdout.strip())

    def test_tag_only_push_does_not_update_branch_baseline(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        self.write_desktop_roster(repo)
        second = self.commit_file(
            repo,
            "f.txt",
            "one\ntwo\n",
            "two",
            author=("Desktop User", "desktop@example.com"),
        )
        self.git(repo, "tag", "drift-tag", second)
        self.git(repo, "push", "--no-verify", "origin", "refs/tags/drift-tag:refs/tags/drift-tag")

        proc = self.run_core_scan(repo, self.scan_input(second, first), remote="origin")
        payload = self.scan_json(proc)

        self.assertEqual(2, proc.returncode)
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])
        self.assertEqual(1, payload["finding_counts"]["baseline_mismatch"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
