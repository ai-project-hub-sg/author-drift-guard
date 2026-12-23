#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Baseline-focused conformance tests."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_author_drift_guard import GuardTestCase, adg, write

LAPTOP = "Laptop User <laptop@example.com>"
DESKTOP = "Desktop User <desktop@example.com>"


class BaselineConformanceTests(GuardTestCase):
    def write_push_reflog(self, repo, ref, entries, default_writer=LAPTOP):
        path = repo / ".git" / "logs" / ref
        lines = []
        for item in entries:
            if len(item) == 3:
                old, new, timestamp = item
                writer = default_writer
            else:
                old, new, timestamp, writer = item
            lines.append(
                "%s %s %s %d +0000\tupdate by push\n" % (old, new, writer, timestamp)
            )
        write(path, "".join(lines))

    def write_desktop_roster(self, repo):
        write(
            repo / "AGENTS.md",
            "> ⚠️ **贡献者身份约定**（Author Identity Policy）\n"
            "> 约定：每次单独询问\n"
            "> 允许身份：Desktop User <desktop@example.com>\n",
        )

    def test_baseline_uses_introduced_author_matching_writer_not_tip(self):
        repo = self.init_repo()
        base = self.commit_file(
            repo,
            "f.txt",
            "base\n",
            "base",
            author=("Desktop User", "desktop@example.com"),
        )
        local = self.commit_file(repo, "f.txt", "base\nlocal\n", "local")
        foreign_tip = self.commit_file(
            repo,
            "f.txt",
            "base\nlocal\nforeign\n",
            "foreign-tip",
            author=("Desktop User", "desktop@example.com"),
        )
        self.git(repo, "update-ref", "refs/remotes/origin/main", foreign_tip)
        self.write_push_reflog(repo, "refs/remotes/origin/main", [(base, foreign_tip, 1700000100)])

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(baseline.available)
        self.assertFalse(baseline.ambiguous)
        self.assertEqual({LAPTOP}, baseline.authors)
        self.assertNotIn(DESKTOP, baseline.authors)
        self.assertNotEqual(local, foreign_tip)

    def test_foreign_only_introduced_push_is_ambiguous_not_baseline(self):
        repo = self.init_repo()
        base = self.commit_file(repo, "f.txt", "base\n", "base")
        foreign = self.commit_file(
            repo,
            "f.txt",
            "base\nforeign\n",
            "foreign",
            author=("Desktop User", "desktop@example.com"),
        )
        self.git(repo, "update-ref", "refs/remotes/origin/main", foreign)
        self.write_push_reflog(repo, "refs/remotes/origin/main", [(base, foreign, 1700000100)])

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)
        self.assertEqual(set(), baseline.authors)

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
            [
                (zero, first, 1700000100, LAPTOP),
                (first, second, 1700000200, DESKTOP),
                (second, missing, 1700000300, DESKTOP),
                (missing, zero, 1700000400, DESKTOP),
            ],
        )

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(baseline.available)
        self.assertFalse(baseline.ambiguous)
        self.assertEqual({DESKTOP}, baseline.authors)

    def test_baseline_multi_ref_same_timestamp_group_keeps_only_writer_matching_author(self):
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

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(baseline.available)
        self.assertEqual({LAPTOP}, baseline.authors)

    def test_same_timestamp_conflicting_writers_are_ambiguous(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "a.txt", "a\n", "a")
        second = self.commit_file(repo, "b.txt", "b\n", "b")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/a", first)
        self.git(repo, "update-ref", "refs/remotes/origin/b", second)
        self.write_push_reflog(repo, "refs/remotes/origin/a", [(zero, first, 1700000200, LAPTOP)])
        self.write_push_reflog(repo, "refs/remotes/origin/b", [(zero, second, 1700000200, DESKTOP)])

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)

    def test_same_timestamp_repeated_push_entries_for_same_ref_are_ambiguous(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "a.txt", "a\n", "a")
        second = self.commit_file(repo, "a.txt", "a\nb\n", "b")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", second)
        self.write_push_reflog(
            repo,
            "refs/remotes/origin/main",
            [(zero, first, 1700000200), (first, second, 1700000200)],
        )

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)

    def test_new_branch_does_not_import_existing_main_history_into_baseline(self):
        repo = self.init_repo()
        base = self.commit_file(repo, "f.txt", "base\n", "base")
        foreign = self.commit_file(
            repo,
            "f.txt",
            "base\nforeign\n",
            "foreign",
            author=("Desktop User", "desktop@example.com"),
        )
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", base)
        self.git(repo, "update-ref", "refs/remotes/origin/dev", foreign)
        self.write_push_reflog(repo, "refs/remotes/origin/main", [(zero, base, 1700000100)])
        self.write_push_reflog(repo, "refs/remotes/origin/dev", [(zero, foreign, 1700000200)])

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)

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
            "%s %s %s 1700000100 +0000\tupdate by push\n"
            "%s %s Writer <w@example.com> 1700000200 +0000\tfetch origin main:fast-forward\n"
            % (zero, first, LAPTOP, first, second),
        )

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(baseline.available)
        self.assertEqual({LAPTOP}, baseline.authors)

    def test_malformed_reflog_line_makes_baseline_ambiguous_instead_of_silent_rollback(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", first)
        path = repo / ".git" / "logs" / "refs" / "remotes" / "origin" / "main"
        write(
            path,
            "%s %s %s 1700000100 +0000\tupdate by push\n"
            "corrupt-reflog-line\n"
            "\n"
            % (zero, first, LAPTOP),
        )

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)
        self.assertIn("reflog", baseline.reason)

    def test_confirmation_event_marks_ambiguous_baseline(self):
        repo = self.init_repo()
        self.git(repo, "remote", "add", "origin", (self.tmp / "ambiguous-remote.git").as_posix())
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", first)
        path = repo / ".git" / "logs" / "refs" / "remotes" / "origin" / "main"
        write(
            path,
            "%s %s %s 1700000100 +0000\tupdate by push\n"
            "corrupt-reflog-line\n"
            % (zero, first, LAPTOP),
        )
        second = self.commit_file(repo, "f.txt", "one\ntwo\n", "two")

        proc = self.run_core_confirm(repo, self.scan_input(second, first), "本次不推", "确认 baseline 证据不完整")

        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        body = proc.stderr.split("-----BEGIN AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----", 1)[1]
        body = body.split("-----END AUTHOR_DRIFT_GUARD_CONFIRMATION_EVENT-----", 1)[0]
        event = json.loads(body)
        self.assertFalse(event["baseline_available"])
        self.assertTrue(event["baseline_ambiguous"])

    def test_reflog_timestamp_regression_makes_baseline_ambiguous(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one" + chr(10), "one")
        second = self.commit_file(repo, "f.txt", "one" + chr(10) + "two" + chr(10), "two")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", second)
        self.write_push_reflog(
            repo,
            "refs/remotes/origin/main",
            [
                (zero, first, 1700000200, LAPTOP),
                (first, second, 1700000100, LAPTOP),
            ],
        )

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)
        self.assertIn("时间戳倒退", baseline.reason)

    def test_missing_reflog_for_existing_remote_ref_makes_baseline_ambiguous(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", first)
        self.git(repo, "update-ref", "refs/remotes/origin/side", first)
        self.write_push_reflog(repo, "refs/remotes/origin/main", [(zero, first, 1700000100)])
        side_log = repo / ".git" / "logs" / "refs" / "remotes" / "origin" / "side"
        if side_log.exists():
            side_log.unlink()

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertFalse(baseline.available)
        self.assertTrue(baseline.ambiguous)
        self.assertIn("缺少 reflog", baseline.reason)

    def test_noop_push_group_rolls_back_to_earlier_introducing_push(self):
        repo = self.init_repo()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        zero = "0" * 40
        self.git(repo, "update-ref", "refs/remotes/origin/main", first)
        self.write_push_reflog(
            repo,
            "refs/remotes/origin/main",
            [
                (zero, first, 1700000100, LAPTOP),
                (first, first, 1700000200, LAPTOP),
            ],
        )

        baseline = adg.compute_baseline(repo, repo / ".git", "origin")

        self.assertTrue(baseline.available)
        self.assertFalse(baseline.ambiguous)
        self.assertEqual({LAPTOP}, baseline.authors)

    def test_multi_remote_baselines_are_isolated(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one\n", "one")
        self.git(repo, "push", "-u", "origin", "main")
        self.write_desktop_roster(repo)
        upstream = self.init_remote("upstream.git")
        self.git(repo, "remote", "add", "upstream", upstream.as_posix())

        self.git(repo, "config", "user.name", "Desktop User")
        self.git(repo, "config", "user.email", "desktop@example.com")
        second = self.commit_file(repo, "f.txt", "one\ntwo\n", "two")
        self.git(repo, "push", "--no-verify", "upstream", "main")
        self.git(repo, "config", "user.name", "Laptop User")
        self.git(repo, "config", "user.email", "laptop@example.com")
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
        self.assertFalse(upstream_payload["baseline_ambiguous"])
        self.assertEqual(0, upstream_payload["finding_counts"]["baseline_mismatch"])
        self.assertEqual(first, self.git(repo, "rev-parse", "origin/main").stdout.strip())

    def test_pushurl_mismatch_degrades_even_when_author_matches_baseline(self):
        repo, _ = self.repo_with_remote()
        first = self.commit_file(repo, "f.txt", "one" + chr(10), "one")
        self.git(repo, "push", "-u", "origin", "main")
        self.git(repo, "config", "remote.origin.pushurl", (self.tmp / "different-push-target.git").as_posix())
        second = self.commit_file(repo, "f.txt", "one" + chr(10) + "two" + chr(10), "two")

        proc = self.run_core_scan(repo, self.scan_input(second, first), remote="origin")
        payload = self.scan_json(proc)

        self.assertEqual(2, proc.returncode, proc.stdout + proc.stderr)
        self.assertTrue(payload["degraded_stale_view"])
        self.assertEqual(0, payload["finding_counts"]["outside_roster"])
        self.assertEqual(0, payload["finding_counts"]["baseline_mismatch"])
        self.assertTrue(any("push URL 与 fetch URL" in item for item in payload["notices"]))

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
