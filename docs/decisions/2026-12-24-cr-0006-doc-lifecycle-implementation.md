# 决策记录：CR-0006 文档生命周期与链接门禁实施（2026-12-24）

| 字段 | 值 |
|---|---|
| 类型 | 决策记录 |
| 日期 | 2026-12-24 |
| 依据版本 | `feat/cr-0006-doc-lifecycle` @ `ef8e0e0`（实施前 HEAD；本记录撰写时实施改动尚未全部提交） |
| 关联文件 | [CR-0006](../changes/CR-0006-doc-lifecycle-link-integrity.md)、[issue #13](https://github.com/ai-project-hub-sg/author-drift-guard/issues/13)、[治理文档写作规范](../guides/writing-readable-governance-docs.md)、[docs/README.md](../README.md)、[document-lifecycle.json](../../governance/document-lifecycle.json)、[checker](../../scripts/check_markdown_lifecycle.py)、[CI workflow](../../.github/workflows/tests.yml) |
| 效力与授权 | 本文件记录用户已作出的设计裁决与本次本地实施授权；仅确认可在本地分支实施并提交；不授权 push、merge、评论 issue/PR、改其他仓库、force push、删除分支或重写历史 |

## 0. 一分钟速览

用户已确认 CR-0006 的六项设计定案：D1-A（活文档稳态检查 + 冻结/版本化文档冻结时一次性检查）、D2-B（未来模板移除状态字段）、D3-B（`docs/README.md` 人类地图 + `governance/document-lifecycle.json` 机器分类）、F7-A（冻结时显式门禁）、F8-A（修改文件 diff 行级检查）、F9-A（inbox 改动保留但独立提交）。随后用户明确指示：“审计通过，推进执行cr-0006的实现”。

本次实施覆盖：机器分类配置、Markdown lifecycle checker、冻结时门禁、CI 显式调用、行为测试、文档地图、根 `AGENTS.md` 单点入口、治理写作指南更新。`.gitignore` 的 `inbox/` 规则和根 `AGENTS.md` 的临时审计意见规则已按 F9 拆成独立 housekeeping commit `ef8e0e0`，不属于 CR-0006 实施本体。

本记录只确认本地实施授权。push、开 PR、merge、issue 评论和任何远端操作仍需用户另行明确授权。

## 1. 授权与证据来源

| 来源 | 内容 | 范围 |
|---|---|---|
| 用户逐项裁决 | D1 选 A；D2 选 B；D3 采用 `docs/README.md` + `governance/document-lifecycle.json` JSON，并要求根 `AGENTS.md` 单点指向 `docs/README.md` | 设计定案 |
| 用户复审裁决 | F7 选 A；F8 选 A；F9 选 A | 冻结时门禁、diff 行级检查、inbox 提交边界 |
| 用户实施指示 | “审计通过，推进执行cr-0006的实现” | 本地分支实施和提交；不扩大为远端授权 |

## 2. 实施决策与偏差

| id | 实施决策 | 后果 |
|---|---|---|
| I1 | checker 实现为 [scripts/check_markdown_lifecycle.py](../../scripts/check_markdown_lifecycle.py)，提供 `steady` 与 `freeze` 两个显式子命令 | 普通 unittest 调 `steady`；CI 必须显式调 `freeze`，未启用时不会伪装成已执行 |
| I2 | `steady` 使用当前 index 的 git 跟踪清单和当前 worktree 内容 | 本地编辑/暂存阶段也能检查当前仓库不变量；ignored/untracked Markdown 不参与 |
| I3 | `freeze` 使用 `HEAD` 树中的分类配置、跟踪路径集合和文件内容 | 门禁语义绑定变更集 postimage，不受调用者未提交脏工作区影响；本地显式运行时需要在提交后的 checkout 上解释结果 |
| I4 | `freeze --base` 先验证 base commit，再要求 base 与 `HEAD` 恰好有一个 merge-base；实际 diff 使用该唯一 merge-base 到 `HEAD` | 等价于正常 PR/push 的三点语义，但无 merge-base 或多 merge-base 时 fail-closed，不把不可信 diff 当无变更 |
| I5 | 修改文件用 `--unified=0` diff 提取 postimage 新增行，再在 postimage 全文中计算 fence 状态；typechange 不属于新增/修改/改名闭集 | 未变更行不阻塞 redaction；新增/修改行在 fence 外才检查链接；无法读取、二进制 diff 或 typechange 导致范围不可信时 fail-closed |
| I6 | CI 使用 `github.event.pull_request.base.sha` 作为 PR 基线、`github.event.before` 作为 push 基线；两者都缺失时 shell 明确失败；全零 SHA 才显式调用 `--initial-commit`；checkout 使用 `fetch-depth: 0` | 漏传基线不会静默跳过；初始提交跳过原因可见；merge-base 计算有完整历史 |
| I7 | `docs/README.md` 只列 canonical 入口和稳定锚点，不复制分类 glob；根 `AGENTS.md` 只加一条指向该地图的链接 | 人类入口和机器配置分离；agent 能发现文档地图，但根 `AGENTS.md` 不承担第二份地图 |

未发现需要偏离 CR-0006 已批准设计的地方。若后续 CI 暴露平台差异，应另记证据并修订本实施或另开后续变更，不回改已冻结结论。

## 3. 主要产物

| 产物 | 作用 |
|---|---|
| [governance/document-lifecycle.json](../../governance/document-lifecycle.json) | layer-4 项目实例机器分类配置，是 checker 的唯一分类权威 |
| [scripts/check_markdown_lifecycle.py](../../scripts/check_markdown_lifecycle.py) | layer-3 稳态与冻结时检查器 |
| [tests/test_markdown_lifecycle.py](../../tests/test_markdown_lifecycle.py) | 分类、路径、稳态、冻结时门禁和 CI 静态契约行为测试 |
| [tests/test_interface_artifacts.py](../../tests/test_interface_artifacts.py) | 将原硬编码 Markdown 链接检查接入 lifecycle checker，并补充文档地图/写作指南静态契约 |
| [.github/workflows/tests.yml](../../.github/workflows/tests.yml) | 显式调用冻结时门禁并保证完整 checkout 历史 |
| [docs/README.md](../README.md) | 人类文档地图与稳定入口 |
| [AGENTS.md](../../AGENTS.md) | 只增加一条指向文档地图的入口链接；inbox 规则属于独立 housekeeping commit |
| [治理文档写作规范](../guides/writing-readable-governance-docs.md) | 更新冻结语义、无状态字段文件头、阶段中性授权、引用写法和决策记录模板 |

## 4. 验证证据

### E1 目标测试组合（2026-12-24，Windows，Python 3.14.7）

命令：

```bash
python -X utf8 -m unittest tests.test_interface_artifacts tests.test_markdown_lifecycle
```

结果：29 tests OK。覆盖分类 schema、`**` 零层目录语义、大小写精确路径、越界/绝对/UNC/盘符路径拒绝、fence 跳过、ignored/untracked 不参与、冻结时新增/改名/修改文件规则、基线缺失和无 merge-base fail-closed、初始提交显式跳过、机器配置缺失 fail-closed、CI 显式调用静态契约。

### E2 workflow YAML 解析（2026-12-24，Windows，Python 3.14.7 + PyYAML 6.0.3）

命令：

```bash
python - <<'PY'
from pathlib import Path
import yaml
data = yaml.safe_load(Path('.github/workflows/tests.yml').read_bytes().decode('utf-8'))
print([s.get('name') for s in data['jobs']['unittest']['steps']])
PY
```

结果：YAML 解析成功；步骤顺序包含 `Checkout`、`Set up Python 3.12`、`Verify shell files checkout as LF`、`Check freeze-time markdown links`、`Run test suite`；checkout `fetch-depth` 为 0。

### E3 根 AGENTS 钩子解析回归（2026-12-24）

使用 `hooks/author_drift_guard.py` 的 `scan_identity_file` 扫描根 `AGENTS.md`，结果为：

```text
policies = ['require_unify']
roster_line_count = 0
outside_roster_lines = 2
invalid_roster = []
marker_errors = []
email_violations = []
docs_readme_link_count = 1
```

与加入 `docs/README.md` 入口前的解析结果一致；新增入口没有引入 `约定：`、`允许身份：` 或 CONSTRAINTS 结构变化。

### E4 全量 unittest（2026-12-24，Windows，Python 3.14.7）

命令：

```bash
python -X utf8 -m unittest discover -s tests
```

结果：188 tests OK，2 skipped。skip 项为既有平台/环境条件测试，不是本实施新增跳过。

## 5. 范围边界与后续事项

- 既有历史 CR、审计意见、推荐建议、决策记录和 conformance 报告均未回改；历史状态字段按快照遗物理解。
- 本实施不引入复制副本、残桩跳转或全量 permalink 改写。
- 引用式链接、带 title 链接和 anchor 精确目标仍不属于本版机器保证；写作指南已建议优先使用普通内联链接。
- inbox housekeeping commit `ef8e0e0` 只包含 `.gitignore` 的 `inbox/` 规则和根 `AGENTS.md` 的临时审计意见规则；CR-0006 实施提交不得把这两行混写为本设计产物。
- 本记录承载实施提交前的本地验证证据；真实 PR/merge 的冻结时门禁结果以 CI 现场执行结果为最终事实源，冻结后不得回写本记录补证。
