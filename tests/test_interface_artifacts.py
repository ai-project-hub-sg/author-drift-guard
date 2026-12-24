#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static validation for frozen interface artifacts."""

import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "check_markdown_lifecycle.py"

spec = importlib.util.spec_from_file_location("check_markdown_lifecycle", str(CHECKER))
markdown_lifecycle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(markdown_lifecycle)


def read_text(path):
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def read_json(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"))


class InterfaceArtifactTests(unittest.TestCase):
    def test_all_json_artifacts_parse(self):
        files = [ROOT / "mechanism.json"]
        files.extend(sorted((ROOT / "schemas").glob("*.json")))
        files.extend(sorted((ROOT / "docs" / "interfaces" / "examples").glob("*.json")))
        self.assertGreaterEqual(len(files), 6)
        for path in files:
            with self.subTest(path=path):
                read_json(path)

    def test_mechanism_descriptor_static_contract(self):
        mechanism = read_json(ROOT / "mechanism.json")
        schema = read_json(ROOT / "schemas" / "mechanism-v1.schema.json")
        self.assertEqual("author-drift-guard.mechanism", mechanism["mechanism_type"])
        self.assertEqual(schema["properties"]["mechanism_type"]["const"], mechanism["mechanism_type"])
        self.assertEqual(schema["properties"]["id"]["const"], mechanism["id"])
        self.assertEqual(schema["properties"]["capability"]["const"], mechanism["capability"])
        self.assertEqual(schema["properties"]["profile"]["properties"]["spec_sha256"]["pattern"], "^[0-9a-f]{64}$")
        self.assertRegex(mechanism["profile"]["spec_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual("README.md#coverage-boundary", mechanism["coverage_boundary_ref"])
        # CR-0002 Slice D:versioned payload 目录 + dispatcher 链式布局
        self.assertEqual("<git-dir>/hooks/author-drift-guard/", mechanism["carrier"]["installed"]["payload_dir"])
        self.assertEqual("<git-dir>/hooks/pre-push.d/10-author-drift-guard", mechanism["carrier"]["installed"]["entry"])

        source = mechanism["carrier"]["source"]
        paths = [source["hook"], source["core"], source["skill"]] + source["installers"]
        for rel in paths:
            with self.subTest(carrier_path=rel):
                self.assertTrue((ROOT / rel).exists(), rel)

    def test_version_is_single_source_for_cli_and_event_example(self):
        mechanism = read_json(ROOT / "mechanism.json")
        event = read_json(ROOT / "docs" / "interfaces" / "examples" / "confirmation-event.json")
        self.assertEqual(mechanism["version"], event["mechanism"]["version"])
        proc = subprocess.run(
            [sys.executable, str(ROOT / "hooks" / "author_drift_guard.py"), "--version"],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(0, proc.returncode, proc.stderr.decode("utf-8", "replace"))
        self.assertEqual(
            "author-drift-guard %s" % mechanism["version"],
            proc.stdout.decode("utf-8", "replace").strip(),
        )
        self.assertTrue(mechanism["version"].startswith("0."), "pre-conformance evidence must remain 0.x")

    def test_config_and_event_examples_match_closed_shape(self):
        config = read_json(ROOT / "docs" / "interfaces" / "examples" / "author-drift-guard.json")
        self.assertEqual({"version", "identity_mechanism", "transition_state", "policy", "roster", "decision_log", "decision_ref"}, set(config))
        self.assertIs(type(config["version"]), int)
        self.assertEqual(1, config["version"])
        self.assertIn(config["identity_mechanism"], ["repo-local-config", "per-commit-c", "equivalent"])
        self.assertIn(config["policy"], ["allow_any", "require_unify", "ask_each_time"])
        self.assertEqual({"format", "path"}, set(config["roster"]))
        self.assertEqual({"path", "section"}, set(config["decision_log"]))

        event = read_json(ROOT / "docs" / "interfaces" / "examples" / "confirmation-event.json")
        required = {
            "schema",
            "version",
            "mechanism",
            "occurred_at",
            "remote",
            "refs",
            "commit_scope",
            "finding_counts",
            "baseline_available",
            "baseline_ambiguous",
            "disposition",
            "reason",
            "reason_sanitized",
            "confirmation_source",
        }
        self.assertEqual(required, set(event))
        event_schema = read_json(ROOT / "schemas" / "confirmation-event-v1.schema.json")
        self.assertFalse(event_schema["additionalProperties"])
        self.assertEqual(required, set(event_schema["required"]))
        self.assertEqual(required, set(event_schema["properties"]))
        self.assertEqual("boolean", event_schema["properties"]["baseline_available"]["type"])
        self.assertEqual("boolean", event_schema["properties"]["baseline_ambiguous"]["type"])
        self.assertEqual(
            {"const": False},
            event_schema["allOf"][0]["then"]["properties"]["baseline_ambiguous"],
        )
        commit_scope_schema = event_schema["properties"]["commit_scope"]
        self.assertFalse(commit_scope_schema["additionalProperties"])
        self.assertEqual({"new_commit_count", "tips_included"}, set(commit_scope_schema["required"]))
        self.assertEqual({"new_commit_count", "tips_included", "tips"}, set(commit_scope_schema["properties"]))
        self.assertEqual("author-drift-guard.confirmation-event", event["schema"])
        self.assertIn(event["disposition"], ["放行并留痕", "加入 roster 后放行", "统一改写后重推", "本次不推"])
        if event["commit_scope"]["tips_included"]:
            self.assertIn("tips", event["commit_scope"])
        else:
            self.assertNotIn("tips", event["commit_scope"])
        encoded = json.dumps(event, ensure_ascii=False)
        self.assertNotIn("@", encoded, "synthetic event example must not contain email-like identity details")

    def test_jsonl_example_and_fixture_are_valid(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import test_author_drift_guard as harness

        for rel in ["docs/interfaces/examples/identity-roster.jsonl", "tests/fixtures/identity-roster.valid.jsonl"]:
            with self.subTest(roster=rel):
                roster = harness.adg.parse_jsonl_roster(ROOT / rel, rel)
                self.assertTrue(roster.full_identities)

    def test_coverage_anchor_and_required_boundary_statements(self):
        readme = read_text(ROOT / "README.md")
        self.assertIn('<a id="coverage-boundary"></a>', readme)
        for phrase in [
            "不能证明提交真的来自哪台物理设备",
            "roster 合法性不等于 per-device authorization",
            "Python 3.8+ 是 contract v2 候选实现的硬依赖",
            "AUTHOR_DRIFT_GUARD_ANSWER",
            "server-side pre-receive/CI",
        ]:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, readme)

    def test_skill_uses_git_path_to_locate_installed_core(self):
        skill = read_text(ROOT / "skill" / "author-drift-guard" / "SKILL.md")
        self.assertIn("git rev-parse --git-path hooks", skill)
        self.assertIn('python "$core" scan <remote> <url>', skill)
        self.assertIn('python "$core" confirm <remote> <url> <disposition> <reason>', skill)
        self.assertNotIn("python hooks/author_drift_guard.py scan <remote> <url>", skill)

    def test_conformance_matrix_skeleton_contains_required_ids(self):
        doc = read_text(ROOT / "docs" / "conformance" / "git-identity-governance-v1.0.0.md")
        for test_id in [
            "ADG-S61-001",
            "ADG-S61-008",
            "ADG-S62-001",
            "ADG-S62-012",
            "ADG-S63-001",
            "ADG-S63-011",
            "ADG-S64-001",
            "ADG-S64-006",
            "ADG-S64-007",
            "ADG-INT-001",
            "ADG-INT-003",
            "ADG-TEST-001",
            "ADG-TEST-003",
        ]:
            with self.subTest(test_id=test_id):
                self.assertIn(test_id, doc)
        # 2026-12-23 最终复审/merge 授权后,状态已从"待复审"推进为"复审通过";
        # 断言锁定的是当前口径:self-assessed conforming,且不代表上游/第三方认证。
        self.assertIn("用户最终复审已通过", doc)
        self.assertIn("不代表上游或第三方认证", doc)

    def test_conformance_matrix_test_references_exist(self):
        doc = read_text(ROOT / "docs" / "conformance" / "git-identity-governance-v1.0.0.md")
        referenced = sorted(set(re.findall(r"`(test_[A-Za-z0-9_]+)`", doc)))
        test_source = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "tests").glob("test_*.py"))
        self.assertGreater(len(referenced), 30)
        for name in referenced:
            with self.subTest(referenced_test=name):
                self.assertIn("def %s(" % name, test_source)

    def test_markdown_links_and_fences(self):
        result = markdown_lifecycle.check_steady(ROOT)
        self.assertEqual([], result.issues)

    def test_consumer_adoption_guide_contract(self):
        skill = read_text(ROOT / "skill" / "author-drift-guard" / "SKILL.md")
        ref_path = ROOT / "skill" / "author-drift-guard" / "references" / "consumer-adoption.md"
        self.assertTrue(ref_path.exists(), "consumer adoption reference must exist")
        guide = read_text(ref_path)
        readme = read_text(ROOT / "README.md")
        docs_map = read_text(ROOT / "docs" / "README.md")

        # CR-0007: frontmatter 同时覆盖 push 触发与 consumer/约束撰写触发
        fm = re.search(r"\A---\n(.*?)\n---\n", skill, re.S)
        self.assertIsNotNone(fm, "SKILL.md frontmatter missing")
        desc = fm.group(1)
        for token in ["git push", "consumer", "约束"]:
            with self.subTest(description_token=token):
                self.assertIn(token, desc)

        # CR-0007: SKILL.md 路由到 reference 且不复制全文
        self.assertIn("references/consumer-adoption.md", skill)
        self.assertIn("必须先读", skill)

        # CR-0007: 必备短语与分层标注
        for phrase in [
            "不复制取值",
            "机器文件位置",
            "不构成设备绑定",
            "contract v2",
            "legacy fallback",
            "多权威",
            "ask_each_time",
            "机器硬错误",
            "机器强制门禁",
            "撰写建议",
        ]:
            with self.subTest(required_phrase=phrase):
                self.assertIn(phrase, guide)

        # CR-0007: 多源头共存四部分
        for phrase in ["不是跨实现撰写权威", "盘点", "decision_log", "让位"]:
            with self.subTest(coexistence_phrase=phrase):
                self.assertIn(phrase, guide)

        # CR-0007: 推荐片段不得含 email 形 token/roster 行/机器文件位置
        frag_match = re.search(
            r"<!-- recommended-fragment:begin -->(.*?)<!-- recommended-fragment:end -->",
            guide,
            re.S,
        )
        self.assertIsNotNone(frag_match, "recommended fragment anchors missing")
        frag = frag_match.group(1)
        self.assertIsNone(
            re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", frag),
            "recommended fragment must not contain email-shaped tokens",
        )
        self.assertNotIn("允许身份：", frag)
        self.assertNotIn("author-drift-guard.json", frag)
        self.assertNotIn(".jsonl", frag.lower())

        # CR-0007: 指南不得包含可被核心识别为约束区边界的独立指令行
        marker_re = re.compile(
            r"^\s*(?:>\s*)*(?:<!--\s*)?CONSTRAINTS:(?:BEGIN|END)(?:\s*-->)?\s*$",
            re.M,
        )
        self.assertIsNone(
            marker_re.search(guide),
            "guide must not contain standalone CONSTRAINTS marker lines",
        )

        # CR-0007: README 与 docs 地图链接同一 canonical reference，且不复制推荐片段
        for doc_name, doc in [("README.md", readme), ("docs/README.md", docs_map)]:
            with self.subTest(linked_doc=doc_name):
                self.assertIn("skill/author-drift-guard/references/consumer-adoption.md", doc)
        frag_policy_lines = [
            line.strip().lstrip("> ")
            for line in frag.splitlines()
            if line.strip().startswith("> 约定：")
        ]
        self.assertTrue(frag_policy_lines, "recommended fragment should contain a 约定 line")
        for doc_name, doc in [("README.md", readme), ("docs/README.md", docs_map), ("SKILL.md", skill)]:
            with self.subTest(no_fragment_duplicate=doc_name):
                self.assertNotIn(frag_policy_lines[0], doc)

    def test_documentation_map_entry_contract(self):
        sys.path.insert(0, str(ROOT / "tests"))
        import test_author_drift_guard as harness

        agents = read_text(ROOT / "AGENTS.md")
        docs_map = read_text(ROOT / "docs" / "README.md")
        self.assertEqual(1, agents.count("[docs/README.md](docs/README.md)"))
        scan = harness.adg.scan_identity_file(ROOT, "AGENTS.md")
        self.assertEqual(["require_unify"], scan.policies)
        self.assertEqual(0, scan.roster_line_count)
        self.assertEqual(2, scan.outside_roster_lines)
        self.assertEqual([], scan.invalid_roster)
        self.assertEqual([], scan.marker_errors)
        self.assertIn("当前 canonical 入口", docs_map)
        self.assertIn("../governance/document-lifecycle.json", docs_map)
        self.assertIn("不复制分类 glob", docs_map)
        for glob_text in [
            "docs/changes/**/*.md",
            "docs/decisions/**/*.md",
            "docs/interfaces/**/*.md",
            "skill/**/*.md",
        ]:
            with self.subTest(duplicated_glob=glob_text):
                self.assertNotIn(glob_text, docs_map)

    def test_writing_guide_templates_omit_realtime_status_fields(self):
        guide = read_text(ROOT / "docs" / "guides" / "writing-readable-governance-docs.md")
        for field in ["状态", "后续状态", "当前有效性"]:
            with self.subTest(status_field=field):
                self.assertNotIn("| %s |" % field, guide)
        self.assertIn("生命周期、修订与复审", guide)
        self.assertIn("引用写法与 permalink 边界", guide)
        self.assertIn("决策记录模板", guide)


if __name__ == "__main__":
    unittest.main(verbosity=2)
