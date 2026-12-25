# 决策记录：LGPL-2.1-only 许可证选择（2026-12-25）

| 字段 | 值 |
|---|---|
| 类型 | 决策记录 |
| 日期 | 2026-12-25 |
| 决策人 | 用户 |
| 关联文件 | [LICENSE](../../LICENSE)、[README.md](../../README.md) |
| 效力与授权 | 本文件记录用户对许可证的选择及本次本地落地授权；不授权 push、merge、release、评论 issue/PR、修改其他仓库、force push、删除分支或重写历史 |

## 0. 一分钟速览

用户明确选择本仓库许可证为 **LGPL-2.1-only**。本次落地只包括：新增根 `LICENSE` 官方文本、在根 `README.md` 增加许可证一节、记录本决策。`only` 表示固定 version 2.1，不自动授权未来版本。

## 1. 用户裁决与证据

在被告知“仓库内没有既有许可证决策；上游 agents-md-authoring 与 ai-project-discovery 都是 LGPL-2.1-only，但那些决策不自动适用于其他项目；该工具会被 consumer 复制/vendor，许可证选择会影响下游使用成本”后，用户在结构化选择中明确选择：

> LGPL-2.1-only

该选择是本文件的唯一批准证据；不存在更早的本仓库许可证决策。

## 2. 决定

1. 本仓库采用 **LGPL-2.1-only**。
2. 根 `LICENSE` 使用 LGPL-2.1 官方全文；不凭记忆改写法律文本。
3. 根 `README.md` 增加许可证一节，说明许可证、决策记录位置和复制/修改的基本合规要点。
4. 后续若考虑改成其他许可证、改成 “or later” 或增加额外例外，必须另经用户明确批准并记录；已发布版本的既有授权不可追溯收回。

## 3. 影响与边界

- LGPL-2.1 是 copyleft：原样复制须保留版权与许可声明；修改后的衍生版本须以 LGPL-2.1 发布。consumer vendor/copy 本工具文件时应保留相应声明。
- 本决定只适用于 `author-drift-guard` 仓库；不自动改变 `agents-md-authoring`、`ai-project-discovery` 或任何 consumer 仓库的许可证。
- 本决定不是法律意见。它记录项目权利人对本仓库未来分发版本的授权选择；对历史未带许可证快照的第三方既有复制行为，不作额外追溯性法律判断。
- 本次落地不表示 release、stable 版本或上游/第三方认证。

## 4. 验证口径

本地落地后应核对：

1. `LICENSE` 与上游已获取的 LGPL-2.1 官方文本字节一致；
2. `README.md` 许可证链接可解析；
3. Markdown 生命周期/链接检查与全量 unittest 通过。
