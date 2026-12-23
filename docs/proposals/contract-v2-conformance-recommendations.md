# 推荐建议：contract v2 conformance 适配路线

| 字段 | 值 |
|---|---|
| 状态 | 历史审计推荐简报 / non-authoritative / 部分推荐已被 2026-12-22 用户裁决取代 |
| 日期 | 2026-12-19 |
| 权威提案 | [CR-0001](../changes/CR-0001-contract-v2-conformance.md) |
| 用途 | 给审计 agent 快速理解推荐路线、重点质疑点与可接受裁决 |

> 本文不是第二份需求权威。若本文与 CR-0001 冲突，以 CR-0001 为准；若 CR-0001 与 upstream profile spec 冲突，以 profile spec 为准并反馈上游。

## 0. 后续裁决状态（2026-12-22）

本文是审计前的历史推荐简报，不再作为当前执行口径。用户已在 [2026-12-22 推进路线裁决](../decisions/2026-12-22-contract-v2-route.md) 中定案：

- D2（Python 核心）：接受；
- D3（PR #2 处理）：**不原样合并，作为 partial/reference 吸收**，取代本文“修正后先合并”的旧推荐；
- D7（hook composition / installer）：**拆为 CR-0002**，取代本文“纳入 CR-0001 同轮解决”的旧推荐；
- 同日文档修正进一步明确：`AGENTS.md` roster 仅作 legacy/迁移兼容，自述式 device-local push policy 不作为核心层；
- 后续授权已扩展为 push 当前分支/开 PR、接口冻结和开始开发；merge、评论 issue、跨仓修改仍未授权；
- [v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 进一步取代 baseline tip-author 口径，并把上游澄清重分类为未来协同事项而非 blocker。

下文保留为审计时推荐意见的历史记录；如与修订后 CR-0001 或裁决记录冲突，以后者为准。

## 1. 一句话推荐（历史版本）

把 PR #2 作为 partial baseline 收口，然后用一个新 implementation conformance 分支完成 issue #3：采用 Python 标准库核心 + 薄 pre-push shim，显式机器配置兼容 legacy AGENTS 与 JSONL roster，输出防回泄的 confirmation event，并同轮解决 hook chain / installer 安全问题，最终以条款级测试矩阵和 `ai-project-discovery` 集成证据回报。

> 2026-12-22 裁决后，本段中的“PR #2 收口方式”和“同轮解决 hook chain / installer”两句已过时：PR #2 不原样合并，只作 reference；完整部署可靠性拆入 CR-0002。

## 2. 审计时推荐裁决表（历史记录）

| id | 推荐裁决 | 置信度 | 理由 | 审计时应挑战什么 |
|---|---|---:|---|---|
| D1 | roster 内身份**不免** baseline 检查 | 高 | profile 明文说“即使合法集合内”也提示；豁免会削弱 config 漂移防线 | 是否会造成多设备/多身份项目确认疲劳；若会，是否应修 upstream 而不是实现偏离 |
| D2 | 接受 Python 3 标准库依赖 | 中高 | JSONL、Markdown 约束区、email token、结构化 JSON 输出都不适合继续用 shell/grep/sed 扩展 | 目标用户环境是否真能假设 Python；是否应提供明确 install-time dependency check |
| D3 | PR #2 小修正后先合并为 partial baseline | 中 | PR 已有 15/15 端到端测试且 fast-forward；拆小步降低后续复杂性 | 是否为了避免合并非 conforming 语义而应直接改造 PR #2 |
| D4 | baseline 初版取最近 push tip 作者 | 中 | 实现简单、偏严格；额外确认方向安全 | spec 是否实际要求“上次 push 全部新引入作者集合”；是否需要上游澄清 |
| D5 | 根级 `author-drift-guard.json` + legacy fallback | 中 | 机器可读、可版本化，且能指向外部 roster/decision_log | 是否形成第二治理权威；是否应改为 decision_log 内嵌机器块 |
| D6 | 完整 conformance 前不声明 stable conforming release | 高 | 避免把 partial implementation 误标为协议合规 | 版本号是否必须立即引入以支撑 mechanism identifier |
| D7 | hook composition 纳入本 CR | 中高 | 两个 guard 竞争同一 `pre-push` 是现实 blocker；不解决则首个集成对象无法确定执法链 | 是否范围过大；是否应拆成独立 CR，但作为落地前置依赖 |

## 3. 审计时推荐实施切片（历史记录）

### Slice 0：口径收口

必须先做，避免错误语义进入主线：

- 明确 #3 active、#1 superseded。
- 修正 PR #2 的 `Closes #1` 表述。
- 修正或标记 PR #2 的 roster 免 baseline 冲突。
- 补 no-baseline notice。

### Slice 1：接口先行

先写机器接口，不写复杂逻辑：

- `mechanism.json`
- `author-drift-guard.json` 配置契约
- confirmation event schema
- coverage boundary 草案
- conformance report 骨架

这一切片适合单独审计，因为它决定后续所有实现边界。

### Slice 2：核心 conformance

实现并测试：

- 结构硬错误三件套；
- scan + baseline 严格语义；
- 四条处置闭集；
- 防回泄 event；
- SKILL 与 hook 同步。

### Slice 3：部署可靠性

实现并测试：

- pre-push dispatcher / chain；
- versioned payload 与 update；
- 安全 uninstall；
- CRLF/LF 防护。

### Slice 4：证据闭环

- 扩展测试矩阵；
- CI matrix；
- apd JSONL roster 合成集成；
- conformance evidence report；
- issue #3 回报草稿。

## 4. 审计时最应优先质疑的 10 点

1. **spec 解释**：`允许身份` 是否真能豁免 baseline？如果不能，PR #2 T10 是否必须反转？
2. **无 baseline 提示**：hook 成功退出时的 stderr/stdout 在各类 git 客户端是否一定可见？若不可见，“仅提示”如何验证？
3. **配置权威**：`author-drift-guard.json` 是否会把 mechanism election / roster authority 复制成第二事实源？若会，如何改成纯指针？
4. **roster schema 兼容**：支持 apd JSONL v1 是否会把这个实现绑死到单个项目格式？format/version 是否足够扩展？
5. **约束区识别**：legacy 无 `CONSTRAINTS` 标记仓库如何判断扫描范围？误扫全文档是否会产生过多硬错误？
6. **hook/agent 分工**：四条处置闭集不全在 hook 内完成，能否仍称 mechanism conforming？audit 应给出明确解释。
7. **非交互确认**：`AUTHOR_DRIFT_GUARD_ANSWER` 类 env 是否会变成绕过人为确认的后门？测试接口与真实使用接口是否应分离？
8. **事件防回泄**：commit sha、remote name、repo path、reason 文本是否也可能间接泄漏身份或私有信息？
9. **dispatcher 安全**：迁移既有 pre-push 时如何保证 stdin、exit code、uninstall rollback 都正确？
10. **范围控制**：CR-0001 是否过大？若拆 CR，哪一部分必须先做，哪一部分可后续做？

## 5. 不建议的做法

- 不建议把 PR #2 原样称为 conforming implementation。
- 不建议继续在 shell 单文件里堆 JSONL/JSON/Markdown parsing。
- 不建议让 pre-push hook 在执行过程中直接改写历史或自动编辑 roster。
- 不建议用自然语言模糊匹配 apd 的 governance 文档作为 roster 配置来源。
- 不建议声明“任何 push 都被强制拦截”；必须明示 hook 未安装、`--no-verify`、其他机器、网页端操作等缺口。
- 不建议为了让 baseline 少报警而静默豁免 roster，除非 upstream spec 先改。

## 6. 可接受的审计结论形态

审计 agent 最好输出以下四类结论，而不是只给“同意/不同意”：

1. **规范映射结论**：issue #3 / profile §6 每条是否被 CR 覆盖。
2. **架构裁决**：Python、配置文件、descriptor、event schema 是否批准或需修改。
3. **范围裁决**：hook composition / installer 是否留在本 CR。
4. **实施前置条件**：PR #2 如何处理、upstream 是否需先澄清、哪些测试是 merge-blocking。

## 7. 推荐验收门槛

只有当以下条件同时满足，才建议在 issue #3 回报“candidate conforming implementation”：

- §6.1/6.2/6.3/6.4 每条都有测试 ID 和结果；
- legacy 与 JSONL roster 都有端到端用例；
- 四条处置闭集全部走通；
- 防回泄测试证明 event/入库文本无身份细节；
- README 与 conformance report 如实声明覆盖边界；
- author-drift-guard 能与既有 pre-push hook 共存；
- apd 复制工作树集成验证通过；
- 所有远端操作另行授权，不把本审计材料当作 push/merge/comment 授权。
