# 决策记录：CR-0004 agent 操作纪律文档化实施授权与实测证据（2026-12-23）

| 字段 | 值 |
|---|---|
| 状态 | 实施完成，本地验证通过，**待用户复审** |
| 日期 | 2026-12-23 |
| 决策人 | 用户 |
| 关联 | [CR-0004](../changes/CR-0004-agent-ops-disciplines.md)、[issue #9](https://github.com/ai-project-hub-sg/author-drift-guard/issues/9)、[issue #10](https://github.com/ai-project-hub-sg/author-drift-guard/issues/10)、[GitHub 操作指引](../../skill/agent-github-operations/SKILL.md)、[CJK 编码纪律](../../skill/cjk-encoding-discipline/SKILL.md) |
| 授权边界 | 授权在 `feat/cr-0004-agent-ops-disciplines` 分支实现 issue #9/#10 需求；**不授权** push、merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook |

## 0. 一分钟速览

CR-0004 已实施完成：两份相互独立的操作指引文档（GitHub 身份/token、CJK 编码纪律）加 AGENTS.md 入口行加 CR 本体。文档引用的全部 GitHub API 路径以只读方式实测通过（证据 E1–E4），凭据获取端到端链路（remote 派生 owner → 本机配置文件查别名 → CredRead → `/user` 验证）逐环实测为真（证据 E6）。两份指引文档不含任何机器/仓库特定值，可原样镜像到任意下游。

实施中有一次用户中途裁决：初稿曾按 issue #10 的备选之一把编码纪律并入 GitHub 操作指引，用户指示「不要把两个issue耦合到一个文档里，编码纪律和git身份要分开撰写文档」「不要人为增加耦合，这是两个不同的问题」——据此拆分为两份独立文档，仅保留边界声明与单向路标引用。

## 1. 授权来源

| 来源 | 内容 | 范围 |
|---|---|---|
| 用户会话指示（2026-12-23） | 「同步最新的main，开一个分支实现issue #9和#10的需求。」 | 分支内实现两个 issue |
| 用户会话中途裁决（2026-12-23） | 「不要把两个issue耦合到一个文档里。编码纪律和git身份要分开撰写文档」「不要人为增加耦合，这是两个不同的问题」 | 交付物结构：两份独立文档 |

未授权事项沿用仓库既有边界：push、merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook。

## 2. 实施前基线【已核实】

- main 已同步至 `ffb49ad`（PR #8 squash merge 后），本地与 origin/main 一致；分支从该点切出。
- 提交身份：仓库本地 `git config` 为 `notebook` 加项目邮箱，与 AGENTS.md「push 前必须统一作者」约定兼容；提交不附任何 AI 署名（AGENTS.md「push 前必须剥离署名」约定）。
- issue #9/#10 正文经认证 API 读取确认（未认证请求遇 rate limit——本身即是操作指引所述「不要裸调 API」的实例）。

## 3. 实施过程纪要

1. 同步 main、切分支（初名 `feat/cr-0004-github-ops-guide`，拆分裁决后为准确反映两个 issue 的覆盖，重命名为 `feat/cr-0004-agent-ops-disciplines`；重命名发生在任何 push 之前，无远端影响）。
2. 以只读 API 调用采集证据 E1–E4（见 §4），全程凭据仅在内存。
3. 写出两份指引文档、CR-0004、AGENTS.md 入口；中途按用户裁决拆分重构。
4. 编写过程本身遵守编码纪律：中文内容直接以 UTF-8 落盘，未经任何脚本字面量内联搬运；行尾按仓库既有惯例 CRLF（autocrlf 入库归一为 LF）。
5. 用户复审初稿后指出文档与本地具体实现耦合（硬编码 owner 账号与凭据别名）、下游同步需逐份修改不合理、issue 与 CR 存在同类泄漏。据此 v2 重构：目标身份改从 remote 派生；账号→别名映射外置到本机配置文件 `~/.github-ops-aliases`（不进 git、不含 secret）；文档与参考实现全部泛化；本机建立配置文件并端到端复测（证据 E6）；按用户授权 scrub issue #9 正文的三处同类泄漏（写后回读校验通过，证据 E7）。issue #10 正文核查无同类泄漏。

## 4. 证据

### E1（CredRead 读取与身份验证）

- 目的：证明操作指引 §2/§4 的核心路径（别名 credential 读取 + `/user` 验证）真实可用。
- 环境：Windows 11、Python 3.14.7、2026-12-23、分支 `feat/cr-0004-agent-ops-disciplines`。
- 命令：Python 3 ctypes P/Invoke 调用 `CredReadW` 读取按账号别名存放的 generic credential（UTF-16-LE blob 探测解码），随后以 `Authorization: Bearer` 头部调 `GET /user`。凭据值与别名值全程只在本机，未打印、未落盘、未入文档。
- 关键输出：credential blob 80 字节，探测为 UTF-16-LE；`GET /user` 返回 `login=ai-project-hub-sg`、`type=User`；退出码 0。
- 结论：login 与仓库 owner 一致，别名约定实测有效；UTF-16-LE 探测逻辑符合指引文档描述。

### E2（仓库 permissions 验证）

- 目的：证明 `GET /repos/{owner}/{repo}` 返回 permissions 对象，可用于写操作前自检。
- 环境：同 E1。
- 命令：`GET /repos/ai-project-hub-sg/author-drift-guard`（同一认证上下文）。
- 关键输出：`permissions` 对象 admin/maintain/push/triage/pull 均为 true；`default_branch=main`；退出码 0。
- 结论：permissions 字段存在且如指引 §4 所述可用。

### E3（workflow runs 与 jobs 路径）

- 目的：证明指引 §5 表中 CI 查询路径可用。
- 环境：同 E1。
- 命令：`GET /repos/ai-project-hub-sg/author-drift-guard/actions/runs?per_page=2`，随后 `GET .../actions/runs/{run_id}/jobs`。
- 关键输出：runs `total_count=4`，最新 run id `51266717448`、status `completed`、conclusion `success`、event `push`；jobs `total=2`，首 job `unittest (ubuntu-latest)` conclusion `success`；退出码 0。
- 结论：两条路径可用，返回结构与指引描述一致。

### E4（check-runs 路径）

- 目的：证明 commit 级 check 查询路径可用。
- 环境：同 E1。
- 命令：`GET /repos/ai-project-hub-sg/author-drift-guard/commits/ffb49ad/check-runs`。
- 关键输出：`total=2`，`unittest (windows-latest):success`、`unittest (ubuntu-latest):success`；退出码 0。
- 结论：路径可用；同时顺带核实 main 顶端 `ffb49ad` 两平台 CI 全绿。

### E5（文档纪律一致性自查）

- 目的：确认实施过程本身未违反所立纪律。
- 事实：全部新文档以 UTF-8 无 BOM 加 CRLF 写入工作树（与仓库既有 md 文件一致，`core.autocrlf=true` 入库归一 LF）；中文内容未经过任何生成脚本的字符串字面量；凭据值未出现在任何文件、日志、对话中。
- 另：实施中读取 issue 正文时曾遇控制台输出 mojibake——按编码文档 §4 的方法处置（写入 UTF-8 文件后以 UTF-8 阅读确认数据未损坏，属显示层噪音），是该纪律的一次实战验证。

### E6（端到端链路：remote 派生加配置文件加 CredRead 加验证）

- 目的：证明 v2 泛化后的完整获取链真实可用——不硬编码任何机器/仓库特定值。
- 环境：同 E1。
- 步骤与输出：`git remote get-url origin` 派生 owner（SSH 形态解析）——成功；读 `~/.github-ops-aliases`（本机已按文档格式建立，key=value 一行）——载入 1 条目且 owner 有对应；按别名 CredRead——成功；`GET /user` 返回 login 与 remote 派生的 owner 完全一致。逐环布尔输出全 true，退出码 0。
- 结论：泛化链路端到端成立；配置文件机制可重建、可移植。

### E7（issue #9 正文 scrub 与回读校验）

- 目的：按用户授权去除 issue #9 正文中三处本机实现细节泄漏（SSH host alias 一处、凭据别名与映射两处），并按编码纪律 E3 回读校验。
- 环境：同 E1；写操作经用户明确指示授权（「检查issue和cr里同样的泄露问题 修正」）。
- 步骤： PATCH `/repos/{owner}/{repo}/issues/9`，body 以 UTF-8 文件显式读入构造（遵守 E1/E2），随后立即 GET 回读比对。
- 关键输出：回读正文中三处泄漏值均不再出现，其余关键字符（标题、各节首尾）与预期一致；退出码 0。
- 结论：issue #9 已 scrub；issue #10 核查无同类泄漏，未改动。

## 5. 本地验证

- `python -m unittest discover -s tests` 全套件跑绿（含 `test_interface_artifacts.py` 对全部新 markdown 的链接/fence 检查），具体数字见提交信息记录时的实跑输出。
- 按 `writing-readable-governance-docs.md` 第 7 节对 CR-0004 执行机器自检（占位符、授权边界、隐私模式）与人工核对。

## 6. 后续决策点（本 CR 不开工，仅登记）

- D1（指引文档的同步范围）：仅本仓 / 用户级配置镜像 / 同步姊妹仓——待用户裁决，见 CR-0004 §5；
- CredRead 等参考实现是否工具化封装（本仓脚本或用户级 helper）；
- 非 Windows 平台的凭据获取约定（当前如实写明「问用户」）；
- issue #9/#10 的关闭与回填评论——需另行授权。
