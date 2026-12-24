# 文档地图

> 本页只列当前 canonical 入口，帮助人和 agent 在需要时找到该读的文档。执行状态、CI 结果、merge 状态请现场查询 git / GitHub PR / issue / Checks，不写在这里。
> 文档生命周期分类的机器权威是 [governance/document-lifecycle.json](../governance/document-lifecycle.json)；本页不复制分类 glob。

<a id="project-entry"></a>
## 项目入口

- 使用、安装、覆盖边界和机制概览：[仓库根 README](../README.md)。
- author-drift-guard 的 agent 行为层：[author-drift-guard skill](../skill/author-drift-guard/SKILL.md)。
- consumer 接入契约与 AGENTS 贡献者约束撰写指南（下游 opt-in、迁移、撰写/修改约束区时必读）：[consumer-adoption](../skill/author-drift-guard/references/consumer-adoption.md)。

<a id="agent-operations"></a>
## Agent 操作纪律

- GitHub issue/PR/CI/merge/API 操作前必读：[GitHub 操作纪律](../skill/agent-github-operations/SKILL.md)。
- 中文等非 ASCII 内容穿过编码边界前必读：[CJK 编码纪律](../skill/cjk-encoding-discipline/SKILL.md)。

<a id="governance-writing"></a>
## 治理文档写作与阅读

- 写 CR、推荐建议、审计意见、决策记录前读：[治理文档写作规范](guides/writing-readable-governance-docs.md)。
- 审阅或实施别人写的治理文档前读：[CR / 推荐建议 / 审计意见阅读指引](guides/reading-cr-proposal-audit.md)。

<a id="interfaces-conformance"></a>
## 接口与 conformance

- [mechanism descriptor v1](interfaces/mechanism-descriptor-v1.md)
- [author-drift-guard.json v1](interfaces/author-drift-guard-config-v1.md)
- [identity roster JSONL v1](interfaces/identity-roster-jsonl-v1.md)
- [confirmation event v1](interfaces/confirmation-event-v1.md)
- 当前 conformance 证据目录：[docs/conformance](conformance/)。目录内报告绑定特定版本和评估轮次，不是实时状态看板。

<a id="governance-evidence"></a>
## 治理证据目录

- CR：[docs/changes](changes/)
- 推荐建议：[docs/proposals](proposals/)
- 审计意见：[docs/audits](audits/)
- 决策记录：[docs/decisions](decisions/)

这些目录主要保存冻结证据。判断当前规则时，优先读本页列出的活文档和 skill；不要把历史 CR 或决策记录中的措辞当作实时状态。
