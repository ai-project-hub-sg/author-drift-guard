# CR-0001 审计意见：`git-identity-governance` contract v2 conformance 适配

| 字段 | 值 |
|---|---|
| 被审计对象 | [CR-0001](../changes/CR-0001-contract-v2-conformance.md) 与 [推荐建议](../proposals/contract-v2-conformance-recommendations.md) |
| 被审计分支 / 提交 | `docs/contract-v2-conformance-cr` @ `c8e348f`（审计时工作区 clean） |
| 审计日期 | 2026-12-19 |
| 审计类型 | 独立文档审计（按 CR-0001 §13 十问与推荐建议 §6 结论形态输出） |
| 总体裁决 | **修订后批准（conditional approval）；不建议原样批准。本意见不构成实施授权，也不授权任何远端操作。** |
| 后续状态 | 本文是 2026-12-19 历史审计。文中“D4 采 tip-author 并等待上游澄清”等表述已被 [2026-12-22 v2 独立演进裁决](../decisions/2026-12-22-v2-independent-conformance-decisions.md) 取代/重分类；实施与 conformance 证据以最新决策链为准 |

审计输入：

- 本仓库：CR-0001、推荐建议、`main`（`6d9b997`）、PR #2 分支 `pr-2-review` / `feat/scan-scope-and-identity-baseline`（`83484b4`）、当前 `.git/hooks/pre-push`、`install.sh` / `install.ps1`、`AGENTS.md`、`README.md`、`SKILL.md`。
- 上游规范：`agents-md-authoring` 的 profile spec `skills/agents-md-authoring/references/profiles/git-identity-governance.md`（v1.0.0，sha256 `4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c`，与 `profile.json` 的 `spec_document.sha256` 一致）、`profile.json`、`references/governance-contract-v2.md`。
- 远端 issue：#1（已被 #3 取代）、#3（协议规范移交与验证对接约定）。
- 首个集成对象：`ai-project-discovery` 仓 worktree `ai-project-discovery-wt-contract-v2`（分支 `feat/contract-v2-consumer`）的 `AGENTS.md`、`docs/GIT_GOVERNANCE.md`、`docs/changes/CR-0002.md`、`governance/identity-roster.jsonl`、`governance/authority-registry.json`、`tools/verify.py`。

---

## 0. 结论速览

| 领域 | 裁决 | 要点 |
|---|---|---|
| 规范映射 §6.1 | 基本覆盖，需补边界 | 补 push-by-URL/path、deletion-only 不触发与检查顺序冲突、sha256 零值、stale ref 视图行为用例 |
| 规范映射 §6.2 | 方向正确，D1 正确 | roster 不免 baseline 符合 spec；D4 tip-author 是保守窄化，需确定性多 ref 规则 + 上游澄清；补齐"允许任意"对 baseline 的豁免口径 |
| 规范映射 §6.3 | 覆盖，但关键语义留白 | 需定义 `identity_mechanism` 枚举/过渡态/legacy 模式、约束区识别算法、配置模式策略优先级、roster 格式命名对齐 |
| 规范映射 §6.4 | 覆盖，需收紧 | "默认不含身份细节"改为**无条件禁止**写入入库事件；补 reason 防泄漏与 SHA 间接指针风险 |
| issue #3 四项接口 | 基本覆盖，需补细节 | mechanism 增加 profile spec_sha256/单一版本源；event 闭集枚举与落库配方；证据报告 hash 配对；覆盖边界补项 |
| 技术路线 D2 | **有条件接受** Python 3 标准库核心 | 需运行时探测（Windows `python3`/`python`/`py -3`）、UTF-8/BOM、安装期检查、缺失 fail-closed、CI 矩阵、核心单一来源 |
| PR #2 处理 D3 | **不建议原样合并** | 除 CR 已列冲突外，PR #2 还有 env 自动应答绕过与"允许任意"提前退出两个缺陷；须先最小修正或保持 open 由 conformance 分支吸收 |
| 范围 D7 | **建议拆出本 CR** | dispatcher / versioned installer / 安全卸载属部署可靠性，不是 §6 conformance 条款；拆为独立 CR，作为部署与 apd 集成前置 |
| 测试矩阵 / 证据 | 方向正确，尚不构成证据 | 现有 PR #2 的"15/15 通过"依赖 `init.defaultBranch` 配置（本机配置来源措辞勘误见 §8；隔离配置后 14/15，且 T1 空转）；测试脚手架需先加固 |
| 事实基线 | 需修正 | CR §1.2 的 15/15 结论需注明环境依赖；§1.3 漏列 PR #2 两个缺陷；apd 迁移当前位于未提交 worktree，集成测试需固定 fixture |

**一句话结论**：CR-0001 的规范判断（尤其 D1 与 D2 方向）基本正确，可作为实施基础；但存在若干规范语义留白、接口细节缺口、PR #2 定位不完整、测试环境依赖和范围过大问题。按本意见修订并满足 §4.3 merge-blocking 测试清单后，建议批准进入实施；G7 部署可靠性建议拆分为独立 CR。

---

## 1. 事实核查（本地复现结果）

### 1.1 已核实为真的 CR 陈述

- `main` 与 `origin/main` 均为 `6d9b997`，工作区 clean；`main` 仅含双层守卫源码、安装脚本、README/AGENTS；无测试、CI、版本文件、mechanism descriptor、conformance 报告或结构化事件输出。
- PR #2 分支基于 `main`，仅领先 1 个 commit（`83484b4`），改动 6 个文件；`tests/run-tests.sh` 含 15 个端到端用例。
- PR #2 hook 的语义与 CR §1.3 描述一致：`允许身份` 内身份免 baseline（`in_allow` 条件直接跳过层 B，T10 断言此行为）；无 baseline 时对合法作者静默放行（T7 未断言任何提示）；无 §6.3 三类结构硬报错；无机制标识、事件输出、证据报告。
- 本仓库 `.git/hooks/pre-push` 为 CRLF 文件（6830 字节），去除 `\r` 后与 PR #2 hook 逐字节一致，硬链接计数为 2；确实不是 `main` 版本，证明现有 hardlink/copy 安装模型会留下过期快照。
- `install.sh -u` 对四个技能目录无条件 `rm -rf "$t"`（第 34 行）；`link_dir` 对含 `SKILL.md` 的既有真实目录也 `rm -rf`（第 24 行）；`install.ps1 -Uninstall` 用 `cmd /c rmdir` 且无论成败都打印 `removed`；两个安装器均无 hook 更新/卸载能力。CR §5.9 对安装器危险的描述成立。
- 上游 profile spec 字节哈希与 `profile.json` 配对一致（`4292304f…`），§6 条款与 issue #3 摘要一致；CR 对 §6.2.2「即使合法集合内也提示」的引用准确，PR #2 的 roster 免 baseline 确实与之冲突。
- apd worktree 的 `governance/identity-roster.jsonl` 为 JSONL v1：首行 `_meta`（`format: "identity-roster"`、`version: 1`、`authority`、`mutation_policy` 四键闭集），数据行字段闭集 `name/email/context/added`，无空行；`AGENTS.md` 含两个 `CONSTRAINTS:BEGIN/END` 区块且约束块内已无 email 取值；`GIT_GOVERNANCE.md` 已声明 decision_log 变更日志表（`日期 / 变化 / 原因证据`，处置闭集 `放行并留痕 / 加入 roster 后放行 / 统一改写后重推 / 本次不推`）。CR §1.4 对 apd 的判断成立。

### 1.2 必须修正的事实基线

**F1：PR #2 的「15/15 通过」依赖机器 git 配置，且 T1 在默认分支解析失败的环境下是空转。**（配置来源措辞勘误见 §8）

复现命令与结果：

```text
# 隔离全局/系统配置后（未注入 init.defaultBranch=main，默认 master）
sh tests/run-tests.sh
→ 通过 14 / 15；失败: T4 已在远端其他 ref 上的提交不重复受检
  原因：! [rejected] main -> main (non-fast-forward)

# 同样隔离后仅注入 init.defaultBranch=main
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=init.defaultBranch GIT_CONFIG_VALUE_0=main sh tests/run-tests.sh
→ 通过 15 / 15
```

根因：`new_sandbox` 用 `git init --bare remote.git` 创建远端，其 `HEAD` 指向不存在的 `refs/heads/master`；`other` 克隆时检出失败（`No commits yet on master...origin/master [gone]`），`commit_as` 在孤儿分支上提交，`git push origin HEAD:main` 因非 fast-forward 被拒。

- T4：`git reset --hard origin/dev` 得到的是无父提交的孤儿提交，随后推 `main` 被远端拒绝，测试失败。
- T1：`other` 的推送失败被 `>/dev/null 2>&1` 吞掉，所谓「平台 merge commit」从未到达远端；随后从 `origin/main` 拉新分支推送自然通过——**该用例在未配置 `init.defaultBranch=main` 的隔离环境下没有真正验证平台 merge 不误报**。

审计要求：

1. 修正 CR §1.2 的事实陈述：注明测试结果依赖 `init.defaultBranch=main`，并修正测试脚手架（`git init -b main` 或显式 `git symbolic-ref HEAD refs/heads/main`；所有 fixture 准备阶段的 push 必须断言成功，禁止静默吞错）。
2. 新的测试矩阵与 CI 必须显式固定初始分支，且不得依赖用户全局 git 配置（测试内设置隔离的 `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_SYSTEM` 更佳）。

**F2：CR §1.3 漏列 PR #2 的两个规范缺陷。**

- **env 自动应答绕过**：PR #2 在检查 `/dev/tty` 之前接受 `AUTHOR_DRIFT_GUARD_ANSWER=yes` 直接放行，无任何「人为确认」与理由，也不区分处置类型。这直接违反 §6.3「人为确认」与 issue #3「确认结果与理由」要求；若按 D3 原样合并，会把一个静默绕过后门带入 `main`。
- **「允许任意贡献者推送」提前退出**：PR #2 在读取任何提交之前就 `exit 0`，不仅跳过名单检查，也跳过 baseline 比对（且未来会跳过 §6.3 结构硬报错）。CR §5.4 只说它可豁免「名单外作者确认」、不得豁免结构错误，但**未说明它是否豁免 baseline 门**；按 §6.2.2 严格读法，baseline 不一致即使在合法集合内也应提示确认，不能豁免。CR 必须明确该口径并给出用例。

**F3：apd 迁移状态位于未提交 worktree。**

`ai-project-discovery-wt-contract-v2` 的 `feat/contract-v2-consumer` 分支工作区处于 modified/staged/untracked 状态（roster、GIT_GOVERNANCE、AGENTS 等尚未提交）。CR §1.4 的「已迁到」目前只在工作区成立。审计要求：apd 集成验证使用**固定 fixture**（复制最小治理布局）或待 apd 合入后 pin commit，不得依赖未冻结工作区。

---

## 2. 规范映射结论（§6 逐条 + issue #3 四项）

### 2.1 §6.1 扫描触发与范围

| 规范点 | CR 覆盖 | 审计判定 |
|---|---|---|
| §6.1.1 任何推送提交的 push 触发；删 ref/纯本地不触发 | 映射表 + 测试矩阵 | 基本覆盖；需补删除 ref 的检查顺序规则（见下） |
| §6.1.2 新引入提交语义（`--not --remotes=<remote>`） | 覆盖 | 覆盖；需补 push-by-URL/path 与 stale view 行为用例 |
| §6.1.3 平台 merge 天然出范围、本地 merge 受检 | 覆盖 | 覆盖（但现有 T1 空转，见 F1） |
| §6.1.4 只查 author 不查 committer | 覆盖 | 覆盖 |
| §6.1.5 首发/ref 视图陈旧降级为一次人为确认 | 覆盖声明 + 边界静态检查 | 需从「文档声明」升级为行为用例 |

**缺口与要求：**

1. **deletion-only 与检查顺序冲突**：§6.1.1 明文「只删远端 ref 不推提交不触发」。CR §5.4 的顺序把结构校验放在扫描之前；若仅删除 ref 时仍跑配置/约束区校验并硬报错，就违反「不触发」。必须明确：无任何待推提交（全部 `local_sha` 为零或 tips 为空）时直接 `exit 0`，不做任何检查；并测试「仓库存在结构违规时删除远端分支仍放行」。
2. **push by URL / local path**：pre-push 的 `$1` 可能是 URL 或路径而非已配置 remote 名，`git rev-list --not --remotes=<URL>` 不会排除任何 remote-tracking ref，导致全历史被当作新引入（方向安全但噪声大，且 baseline 无 remote 名可查）。需定义：若 URL 能匹配某已配置 remote 的 fetch/push URL 则映射为 remote 名；否则按无 baseline + 全量扫描降级为一次确认，并写入覆盖边界；补用例。
3. **零 SHA 长度**：PR #2 硬编码 40 个零；sha256 仓库（64 位）下删除 ref 的零值识别会失效。实现应按「全零十六进制且长度匹配」判定，并覆盖 lightweight/annotated tag 指向非 commit 对象（tag-of-blob/tree）的健壮处理。
4. **stale ref 视图**：补行为用例——本地从未 fetch 远端已有提交时，推送应落入「暂停 + 人为确认」而非静默放行；同时在覆盖边界声明方向安全性。
5. **多 ref / `--all` / `--mirror` / 强推**：测试矩阵已列多 ref、强推；建议补 `--all` 与「单次 push 混合更新+删除」用例。

### 2.2 §6.2 漂移判定基准

| 规范点 | CR 覆盖 | 审计判定 |
|---|---|---|
| §6.2.1 合法集合 = 当前 config 身份 ∪ roster | 覆盖 | 覆盖；需明确匹配规则与未设置 config 时的行为 |
| §6.2.2 baseline 不一致即使在合法集合内也提示 | 覆盖（D1 正确识别 PR #2 冲突） | 方向正确；需明确「允许任意」对 baseline 的豁免口径 |
| §6.2.3 baseline 来自 reflog `update by push` 还原提交作者，非 reflog 身份行 | 覆盖（§5.5） | 需增加「reflog 身份行 ≠ 提交作者」专门用例 |
| §6.2.4 无记录只提示不拦截 | 覆盖（§5.5.3） | 需断言提示可见且不静默；需与名单门独立（首发非法作者仍拦截） |

**缺口与要求：**

1. **D1 裁决**：同意「roster 不免 baseline」。spec 文本「即使前者在合法集合内，也提示差异」没有 roster 豁免例外；PR #2 T10 必须反转为「roster 内身份与 baseline 不一致 → 提示 + 人为确认」。由此带来的多设备/多身份确认疲劳，应通过上游澄清/修订（例如持久化的有意身份切换记录）解决，**不得在实现中静默偏离**。
2. **「允许任意贡献者推送」口径**：CR §5.4 只说明豁免名单外确认。必须显式定案并测试：
   - 推荐严格口径：该约定只使所有作者进入合法集合（豁免名单门），**baseline 门仍按 §6.2.2 提示 + 人为确认**；结构硬错误同样不可豁免。
   - 若项目确实需要免 baseline 提示，应作为上游 spec 澄清项，而不是实现默认豁免。
3. **D4 baseline 粒度**：CR 推荐「最近 `update by push` 的 remote-tracking ref tip 提交作者」。这是比 spec 字面（「上次 push 引入提交的作者」）更严格的保守解释，方向安全，但有两个问题：
   - **多 ref 并列时未定义**：一次 push 更新多个 ref 会产生同一时间戳的多条 reflog 记录，PR #2 的 `sort -rn | head -5` 对同时间戳条目排序不稳定，baseline 取哪个 tip 是任意的。建议规则：取最近一次 push（最新时间戳组）**所有被更新 ref 的 tip 提交作者集合**，baseline 匹配该集合中任一作者即视为一致；这仍严格且确定性。
   - **tag-only push**：推送 tag 不产生 `refs/remotes/<remote>/` 下的 reflog 条目，baseline 不会随 tag push 更新；删除 ref 的 reflog 条目 new 为零值。需明确跳过零值/无效 tip 并定义回退规则（无有效记录 → 仅提示）。
   - 建议在 CR §11 风险表之外，单列「规范解释差异」并在实施前向上游提出澄清：baseline 应为 tip 作者、tip 作者集合，还是上次 push 引入提交的作者集合。
4. **baseline 来源验证用例**：构造「提交作者 A、推送者 config 身份 B」的历史，验证 baseline 取 A 而非 B（防止实现误读 reflog 身份行）。
5. **合法集合匹配规则**：需文档化并测试——完整 `name <email>` 精确匹配；legacy `允许身份：email` 仅按 email 匹配任意 name；JSONL 条目按 `name + email` 精确匹配（或按 email，需定案）；空白修剪；大小写是否折叠（建议不折叠）；`user.name`/`user.email` 未设置时的行为（不得拼出 `" <>"` 误匹配）。
6. **无 baseline 提示可见性**：成功 push 时提示写 stderr 并在测试中断言输出包含明确提示文本；同时测试「无 baseline + 名单外作者」仍暂停确认（两个门独立）。

### 2.3 §6.3 两类检查门

| 规范点 | CR 覆盖 | 审计判定 |
|---|---|---|
| email 形 token 硬报错（与 config 是否一致无关） | 覆盖 | 覆盖；约束区/legacy 块识别算法留白，需补 |
| repo-local 缺 local user.* 硬报错（未声明过渡态） | 覆盖（§5.3 config 字段） | 留白多：机制枚举、过渡态语义、legacy 模式行为未定义 |
| roster 多权威/不可解析硬报错 | 覆盖 | 需补多源判定规则、格式命名对齐、自包含 schema |
| 名单外作者 → 暂停 + 人为确认 | 覆盖 | 覆盖；需四处置端到端用例与 hook 交互设计 |
| baseline 不一致但在合法集合 → 提示 + 人为确认 | 覆盖（D1） | 覆盖（见 §2.2） |
| 首次推送/无 reflog 仅提示不拦截 | 覆盖 | 覆盖（见 §2.2） |
| 四条处置闭集 + 结果与理由可记入 decision_log | 覆盖（§5.6/§5.7） | 需明确 hook 如何收集处置与理由、事件如何落入表格型 decision_log |

**缺口与要求：**

1. **结构硬错误不可被「允许任意」绕过**：必须作为显式测试用例（`允许任意` + 约束块 email token / roster 不可解析 / repo-local 缺 user.* 均须 exit 1）。同时明确：结构硬错误不产生「人为确认事件」（不是确认，是硬失败）。
2. **约束区识别算法**：CR 只写「约束区扫描；legacy policy block 兼容扫描」，需给出可判定规则：
   - 有 `CONSTRAINTS:BEGIN/END` 标记：扫描所有标记区块；处理多区块（apd 有两个）、未闭合/嵌套标记（建议硬报错或明确降级）；区块外不扫描。
   - 无标记的 legacy 仓库：仅扫描「贡献者身份约定 / Author Identity Policy」块引用块（从该标题行起连续 `>` 行至首个非引用行），**不得扫描全文件**，否则会误伤信息区合法邮箱（如安全联系人）。
   - 无标记且无 legacy 约定块：视为无约束区，结构检查空过。
   - 这是比 spec「约束区（CONSTRAINTS 区块）」更宽的 legacy 兼容扩展，需在文档中标注为兼容行为，并写明「唯一逃逸路径是把内容移出约束区，不设任何白名单/豁免」。
3. **email 形 token 定义**：给出正则与边界；明确 scp 风格 SSH URL（`git@github.com:org/repo`）在约束区内也会被匹配为 email 形 token（项目应移出约束区，不得豁免）；`mailto:`、占位符同理。需有对应测试。
4. **legacy roster 行语法**：明确合法形态（`name <email>`、纯 email、行尾 `#` 注释、空白）；非法行（缺 email、多个 email、空值）必须硬报错并给迁移指引。`允许身份：` 仅在其所在约束块内生效；块外出现不视为 roster（避免信息区注入），并说明处理方式。
5. **`AGENTS.override.md`**：SKILL 声称同时读 `AGENTS.md` 与 `AGENTS.override.md`，但 CR 与现有 hook 均未提及。需定案：legacy 模式下 override 文件中的约定/roster 行如何参与（建议：若两文件都含 `允许身份：` 行 → 多权威位置硬报错；否则按 override 优先或合并规则明确），并补测试；否则 skill/hook 语义不一致。
6. **`identity_mechanism` 与 repo-local 校验**：
   - 配置需定义闭集枚举，对应 spec §4：`repo-local-config`（一等默认）/ `per-commit-c`（条件合法）/ `equivalent`（显式例外）。
   - 硬报错仅在 `repo-local-config` 且 `transition_state=false` 且 `git config --local user.name/user.email` 任一缺失/为空时触发；`per-commit-c` / `equivalent` 跳过该检查。
   - **legacy 模式（无配置文件）没有机制声明**：不得触发 repo-local 硬报错，否则大量仅用全局 config 的存量项目会突然被阻断。需明确并在覆盖边界/文档中说明。
   - `transition_state=true` 的语义、是否允许与 `repo-local-config` 之外组合、是否输出提示，需定义并测试。
7. **配置模式与 legacy `约定：` 行**：
   - apd 的 `AGENTS.md` 中 `约定：` 行已是机制+指针的自然语言句子，不再是三枚举值。配置模式下必须明确：该行是否还参与策略解析？推荐配置模式以配置文件的可选 `policy` 字段（`allow_any` / `require_unify` / `ask_each_time`，默认 `ask_each_time`）为准，legacy `约定：` 行仅作说明；或至少规定「仅精确枚举值生效，其余按默认」。需给出从 `约定：允许任意贡献者推送` 迁移到配置字段的映射指引并测试，避免迁移后策略静默失效或误触发硬拦截。
   - 同时明确 `policy=require_unify` 下命中时是否输出事件（建议：政策型硬阻断不是人为确认，不输出 confirmation event，仅输出阻断指引）。
8. **roster 多权威与格式**：
   - 多源判定至少覆盖：配置声明外部 roster + `AGENTS.md` 出现 `允许身份：` 行；`AGENTS.md` 与 `AGENTS.override.md` 同时出现 roster 行；配置声明 `agents-md-legacy-lines` 但路径外仍有 roster 行 → 硬报错。
   - 配置格式名 `identity-roster-jsonl-v1` 与 apd `_meta` 的 `format: "identity-roster"` + `version: 1` 不是同一字符串：必须定义映射并校验 `_meta.format == "identity-roster"` 且 `_meta.version == 1`，不能字面比较；未知 format/version 一律硬报错。
   - 支持格式的 schema 必须**在本仓库自包含文档化**（不能只说「兼容 apd 当前格式」），并保持与 apd `tools/verify.py` 的闭集校验一致（`_meta` 四键闭集、数据行 `name/email` 必填 + `context/added` 可选、未知字段违规、无空行、`_meta` 仅首行、name+email 不重复、email 形校验），否则两仓 schema 会漂移。
   - 缺 roster 文件、不可读、非 UTF-8、坏 JSON、首行非 `_meta`、数据行含 `_meta`、空行等均须硬报错并测试。
9. **hook 交互与四处置**：PR #2 只有 yes/no 提示，无法区分处置闭集与理由。建议 hook 交互明确呈现 4 个编号选项并要求理由：选 1 放行并输出事件；选 2/3/4 阻断并输出对应处置事件与后续指引（更新 roster 后重推 / 改写历史后重推 / 本次不推）。无 tty 一律阻断。事件输出写 stderr 并带起止标记。测试覆盖四条路径的端到端流程（含 option 2 更新 roster 后重推通过、option 3 改写后重推通过）。

### 2.4 §6.4 防回泄

CR 方向正确（人类面板与入库事件分离、roster 例外仅写入 roster），但需收紧：

1. **无条件省略，而非「默认省略」**：§6.4 要求「检出详情只在对话中呈现，入库文本只写数量与处置结果」。事件块作为拟入库文本，应**始终不包含**被检出身份细节，不存在 opt-in 开关；`identity_details: "omitted-by-default"` 改为固定省略或删除该字段，文档不得暗示可选包含。
2. **reason 字段防泄漏**：reason 是自由文本，用户可能写出「因为这是旧邮箱 old@x」而把被拒/被抹除身份带进入库事件。实现必须对 reason 做检测：若包含任一被检出身份（email 或 name，name 需防误伤短名）则拒绝原样输出并替换为占位符/告警，测试覆盖。
3. **SHA 间接指针**：`tips` 记录的是被检出提交的 SHA；在「统一改写后重推」/「本次不推」路径，这些提交可能仍可达（reflog、其他远端、共享分支），SHA 可间接指向含身份信息的 commit 对象。issue #3 要求事件含「涉及提交范围」，因此至少应：在文档披露该残余风险；对改写/拒绝路径考虑只记录 ref 名与数量、或省略旧 tips（放行路径 tips 已推送到远端，无额外泄漏面）。测试与 schema 需相应定义。
4. **其他字段**：remote 只记逻辑名不记 URL（含凭据/私有路径）；不记仓库本地路径；ref 名可能含人名等，文档提示。
5. **SKILL 同步**：SKILL 第 4 步「无论选哪项都写 AGENTS.md」在配置模式下会与项目治理冲突（约束区变更需项目授权、roster 增删有 mutation_policy、事件应记入 decision_log）。需按模式分支：legacy 模式写 AGENTS 约定块；配置模式只产出事件供落入 decision_log，更新 roster 须遵循项目声明的 mutation_policy，不擅自改约束区。

### 2.5 issue #3 四项对接接口

| 接口 | CR 覆盖 | 审计要求 |
|---|---|---|
| 1 机制标识 | `mechanism.json` 草案 + README mapping 示例 | 增加 `profile.spec_sha256`（`4292304f…`）与 `profile.id/version`；版本单一来源（`mechanism.json` 或 VERSION 二选一，测试一致）；提供 `--version` 输出 installed/source 版本；carrier 同时描述源码布局与安装布局；静态校验测试（字段、路径存在、anchor 存在） |
| 2 确认留痕输出 | 事件块草案（§5.6） | disposition 固定为与 apd 变更日志一致的四个中文闭集字符串并测试；增加 `confirmation_source`（`interactive-tty` / `agent-mediated` / `test-env`）；定义 reason 采集与脱敏；给出 apd 表格型 decision_log 的落库配方（日期/变化=`漂移确认：<处置>`/原因证据=触发场景+数量+理由）；事件仅用于人为确认（clean pass 与结构硬错不发）；schema 校验测试 |
| 3 conformance 证据回报 | `docs/conformance/` 矩阵骨架（阶段 1/4） | 报告须含 profile id/version/spec_sha256、mechanism version、测试命令与环境矩阵、逐条款（6.1.1–6.1.5、6.2.1–6.2.4、6.3 各行、6.4）到测试 ID 的映射与结果、负向用例、残余缺口与覆盖边界；离线可复现、不依赖会话链接；措辞为「candidate conforming implementation，待协议侧评审」，不自称最终认证 |
| 4 触发覆盖声明 | §9 草案 + README/报告固定小节 | 增补：push-by-URL/path 无 baseline 与全量扫描降级；GUI/libgit2 等不执行 git hook 的客户端；`core.hooksPath`；测试用 env 应答面（若保留必须显式门控并声明为绕过面）；Python 运行时缺失时 fail-closed；skill 层非机器保证；baseline 仅本机 reflog；非 server-side；删 ref 不触发；`允许任意` 的实际豁免范围；tag-only push 不更新 baseline |

---

## 3. 架构裁决（D1–D7 逐项）

| id | 审计裁决 | 理由与条件 |
|---|---|---|
| D1 roster 不免 baseline | **同意** | spec 明文「即使前者在合法集合内，也提示差异」；PR #2 T10 必须反转。多身份确认疲劳走上游澄清/修订，不在实现静默偏离。同时明确「允许任意」只豁免名单门、不豁免 baseline 门（或作为上游澄清项）。 |
| D2 Python 3 标准库核心 | **有条件接受** | 见 §3.1：运行时探测、UTF-8/BOM、安装期检查、缺失 fail-closed、CI 矩阵、核心单一来源。 |
| D3 PR #2 处理 | **不建议原样合并；倾向保持 open 由 conformance 分支吸收** | 若坚持「小修正后先合并」，必须先完成：T10 反转 + 测试反转、无 baseline 提示（可见、有断言）、移除/门控 `AUTHOR_DRIFT_GUARD_ANSWER`、明确「允许任意」豁免范围、测试脚手架去环境依赖。PR 描述不得称 conforming，不得把 #1 关闭为 completed。鉴于 Python 重写会取代该 shell 实现，合并即将被替换且语义需反转的中间态收益有限。 |
| D4 baseline 粒度 | **有条件接受 tip-author 作为保守 v1 解释** | 必须：确定性多 ref 规则（推荐最近 push 时间戳组内所有更新 ref 的 tip 作者集合）；跳过删除/无效 tip；明确 tag-only push 行为；文档标注规范解释差异并向 upstream 提澄清（tip 作者 vs 作者集合）。若上游澄清为作者集合，再按澄清调整。 |
| D5 根级配置 + legacy fallback | **有条件接受** | 见 §3.2：纯机器指针定位、闭集 schema、策略优先级、legacy 行为、多权威规则、自包含 roster schema、`decision_ref` 可选追溯。不得称其为治理权威或第二决策源。 |
| D6 版本策略 | **同意** | SemVer；完整 conformance 证据前用 `0.x` 或明确 pre-conformance，不宣称 stable conforming；版本单一来源并测试一致；mechanism descriptor 绑定 profile spec_sha256。 |
| D7 hook composition / installer | **建议拆出本 CR** | 属部署可靠性，非 §6 conformance 条款；拆为独立 CR（见 §4.1），作为真实部署与 apd 集成前置，但不阻塞 §6 行为与接口证据的评审。若保留在本 CR，必须独立切片、独立审核门。 |

### 3.1 Python 核心的技术条件

接受 Python 3 标准库路线的同时，以下为实施前置条件：

1. **版本与依赖**：声明最低 Python 版本（建议 ≥3.8，与主流系统自带一致）；零第三方包；不联网。
2. **解释器探测**：Windows Git Bash 常只有 `python` 或 `py -3` 而无 `python3`，且存在 Windows Store 占位别名。hook shim 需依次探测可用解释器并验证 `--version` 可执行；安装器安装时检查并给出明确错误。
3. **运行时缺失 fail-closed**：若 hook 运行时找不到解释器，应以明确错误阻断 push（而非静默放行），并在覆盖边界声明。
4. **编码**：
   - 读取 `AGENTS.md` / 配置文件 / roster 使用 `utf-8-sig`（仓库已有 PowerShell 5.1 加 BOM 的历史，`install.ps1` 当前带 BOM，AGENTS 文件未来也可能带 BOM）。
   - 向终端输出中文前将 stdout/stderr 重配为 UTF-8（`reconfigure(encoding="utf-8", errors="replace")`），避免 Windows 控制台 cp936/gbk 触发 `UnicodeEncodeError`；测试覆盖中文输出。
5. **核心单一来源**：hook 与 SKILL/agent 层必须调用同一套扫描/校验逻辑（建议核心放在 skill 内或 hooks 内唯一位置，另一处引用/安装时复制并校验哈希），避免 SKILL 里的 shell 片段与 Python 实现语义漂移。建议提供只读 CLI 子命令供 agent 调用（如 `check` / `scan` / `--version`）。
6. **git 调用细节**：显式解析 `--show-toplevel` / `--git-common-dir`（worktree 场景 reflog 在 common dir；注意相对路径解析）；`--remotes` 模式对 URL/path 的降级；全零 SHA 不硬编码 40 位；`core.logAllRefUpdates=false` 时无 baseline 的处理；`safe.directory` 等环境异常给出清晰错误。
7. **CI 矩阵**：Ubuntu / macOS / Windows Git Bash 都跑测试；显式固定 `init.defaultBranch`；测试隔离全局/系统 git 配置。

### 3.2 配置契约需补齐的语义（D5 条件）

建议配置文件 `author-drift-guard.json`（version 1，闭集 schema，未知字段/未知 version fail closed）至少明确：

```json
{
  "version": 1,
  "identity_mechanism": "repo-local-config",
  "transition_state": false,
  "policy": "ask_each_time",
  "roster": {
    "format": "identity-roster-jsonl-v1",
    "path": "governance/identity-roster.jsonl"
  },
  "decision_log": { "path": "docs/GIT_GOVERNANCE.md", "section": "变更日志" },
  "decision_ref": "docs/GIT_GOVERNANCE.md#..."
}
```

- `identity_mechanism` 闭集：`repo-local-config` / `per-commit-c` / `equivalent`；repo-local 硬检查矩阵见 §2.3 第 6 条。
- `policy` 闭集：`allow_any` / `require_unify` / `ask_each_time`（默认 `ask_each_time`），替代/映射 legacy `约定：` 三枚举；明确配置模式与 legacy 行优先级。
- `roster`：配置存在时，roster 只认配置声明；`format=agents-md-legacy-lines` 时 path 指向含 `允许身份：` 行的 AGENTS 文件；未声明 roster 时视为空 roster，此时 AGENTS 中出现 `允许身份：` 行按多权威/未声明 roster 处理（需定案并测试）。
- `decision_ref`：可选，指向项目 decision_log 中机制选举/roster 权威的决策记录，支撑「decision_log 可追溯」；配置本身仍只是机器指针。
- **无配置文件 = legacy 模式**：沿用 AGENTS 约定块解析与三枚举策略；仅执行对 legacy 适用的结构检查（约束区/legacy 块 email 卫生、roster 行语法）；不执行 repo-local 硬检查、不读取外部 roster；legacy 模式边界需文档化。
- 迁移指引：legacy `约定：允许任意贡献者推送` → 配置 `policy: "allow_any"`；apd 需新增该配置文件（含 roster/decision_log 指向），且 apd 侧改动受其自身约束区/治理授权流程约束，不在本 CR 预授权。

### 3.3 事件与 decision_log 落库（接口 2 条件）

- 事件 schema 闭集并做机器校验测试；`disposition` 精确取值：`放行并留痕` / `加入 roster 后放行` / `统一改写后重推` / `本次不推`（与 apd 变更日志声明一致）。
- 事件块用固定 BEGIN/END 标记包裹纯 JSON（块内无多余文本），便于 agent/人解析与复制；输出到 stderr。
- 事件仅由人为确认产生：clean pass、结构硬错、政策型硬阻断不输出 confirmation event。
- 提供落库配方（写入 SKILL 与文档）：
  - 表格型 decision_log（apd）：`日期=occurred_at 日期`；`变化=漂移确认：<disposition>`；`原因/证据=<refs/new_commit_count/finding_counts/baseline_available 摘要>；理由=<reason>`，事件块可附于表下或作为证据引用。
  - 章节型 decision_log：原样粘贴事件块。
- 防回泄见 §2.4：无身份字段、reason 脱敏、tips 风险说明、不含 URL/本地路径。

### 3.4 mechanism 标识（接口 1 条件）

- `mechanism.json` 增加：`profile.id`、`profile.version`、`profile.spec_sha256`（`4292304f…`）；`version` 与单一版本源一致；`carrier` 同时说明源码路径与安装后布局；`coverage_boundary_ref` anchor 存在性测试。
- 提供 `--version`（及安装状态查询），事件中的 mechanism version 与实际运行版本一致并有测试。

### 3.5 hook / agent 分工（CR §13 Q5）

接受「hook 拦截 + skill/agent 完成 roster 更新、历史改写、登记」的分工，理由：

1. profile §6 约束机制的可观察语义行为，不规定载体；双层结构本来就是本仓库定位。
2. hook 在 pre-push 事务中途不改写历史/roster/工作区是正确设计，避免半完成状态与递归。
3. 但 conformance 证据必须覆盖**端到端**：hook 对 2/3/4 必须确定性阻断并输出对应事件；更新 roster 后重推、改写后重推、本次不推均有可复现测试；SKILL.md 必须同步更新并在测试中做语义一致性检查（如关键规则文本/CLI 调用）。若缺少 agent 层，hook 的安全底线仍成立（1 可交互放行，2/3/4 阻断）。

### 3.6 dispatcher / installer（若拆出，作为 CR-0002 要求）

1. **dispatcher**：必须同时转发 `"$@"`（remote 名与 URL）与捕获的 stdin 给每个子 hook；保留子 hook 的 stdout/stderr；任一非零即失败并保留非零退出码；按确定顺序（`LC_ALL=C`）执行；忽略非可执行/`.sample` 并给出提示；自身带所有权标记；空目录退出 0。测试需覆盖 ai-signature-guard 现有 hook（依赖 `$1/$2` 与 stdin）被正确链式执行。
2. **迁移与卸载**：既有未知 `pre-push` 迁移为 `pre-push.d/99-existing` 前保留备份与权限；若既有文件已是本工具 dispatcher 则幂等；卸载只删除 manifest 清单内且校验和匹配的文件/条目；若只剩 `99-existing` 则恢复为 `pre-push`；绝不递归删除未知目录。
3. **修复现有危险路径**：`install.sh -u` 不得对四个路径无条件 `rm -rf`，仅当确证为本工具链接/带所有权标记目录才移除，否则警告跳过；`link_dir` 不得 `rm -rf` 含 `SKILL.md` 的未知真实目录（至少备份或要求 `--force`）；`install.ps1 -Uninstall` 不得在 `rmdir` 失败时仍打印 `removed`。
4. **版本化 payload**：复制到 `.git/hooks/author-drift-guard/`，写 manifest（工具 id、version、文件列表+哈希、源路径、安装时间）；原子更新；`--update` / `--status`；LF 规范化与校验（当前本地 hook 为 CRLF 快照即为反例）；空格/中文路径测试。
5. **共存安装顺序**：若先装本工具 dispatcher，再运行 ai-signature-guard 安装器，后者会因 `pre-push` 已存在而拒绝安装；需在 README/迁移指引说明手动加入 `pre-push.d/20-ai-signature-guard` 或调整安装流程；在覆盖边界如实说明。
6. **测试**：安装→更新→卸载回滚往返；迁移第三方 hook；参数/stdin/退出码转发；LF/CRLF；Python 缺失 fail-closed；Windows PowerShell 5.1 与 Git Bash 行为。

---

## 4. 范围裁决与实施前置条件

### 4.1 建议拆分

| 单元 | 内容 | 建议 |
|---|---|---|
| Slice 0（前置） | PR #2 口径收口：#1 superseded 标注、PR 描述不误关 #1、最小语义修正或保持 open 由后续分支吸收 | 先于实施，需当次授权远端操作 |
| CR-0001（核心） | G1–G6、G8：§6 行为实现、config/mechanism/event 接口、SKILL 同步、测试矩阵、conformance 报告、apd 固定 fixture 集成 | 本 CR 主体，修订后批准实施 |
| CR-0002（部署可靠性） | G7：dispatcher/chain、versioned payload、安全卸载、CRLF/LF、installer 测试 | 拆出独立 CR；作为真实部署与 apd 集成前置，不阻塞核心 conformance 评审 |
| 上游澄清 | baseline 作者集合 vs tip 作者；「允许任意」是否豁免 baseline；如需要，过渡态/legacy 约束区解释 | 以 issue/评论形式提出（需另行授权），不阻塞按严格方向实现 |

### 4.2 上游澄清清单（不阻塞按严格解释先实现）

1. §6.2.2/§6.2.3 baseline 语义：应为「上次 push 引入提交的作者集合」还是「tip 提交作者（集合）」？多 ref push 如何定义？
2. `约定：允许任意贡献者推送` 是否豁免 baseline 提示/确认，还是仅豁免名单外作者门？
3. 无 `CONSTRAINTS` 标记的 legacy 约定块是否属于 `identity-value-hygiene` 的「约束块」作用域（实现按兼容扩展扫描，需确认不视为偏离）。

### 4.3 Merge-blocking 测试清单（最低要求）

**§6.1**

- 平台 merge 已在远端 → 推新分支不误报（修复脚手架后真实落地平台 merge commit，断言 fixture 前置成功）。
- 本地错误身份 merge → 命中；committer 漂移（author 合法）→ 不误报；多 ref 并集；lightweight tag 无新提交放行；annotated tag 新提交受检；全新远端首发；强推；删除 ref 不触发（即使仓库有结构违规也放行）；push by URL/path 降级确认；stale ref 视图降级确认；`--all` 与混合更新/删除。

**§6.2**

- config 漂移命中；roster 内身份但不同于 baseline → 提示确认（反转 T10）；无 baseline 提示可见且放行；无 baseline + 名单外作者仍暂停；baseline 取提交作者而非 reflog 身份行；多 ref 上次 push baseline 确定性；有意变更后自愈；多 remote 隔离；reflog 关闭/gc；tag-only push 行为。

**§6.3**

- email token 等于 config 仍硬失败；合法 roster 行不误报；`允许任意` 不能绕过三类结构硬错；多 CONSTRAINTS 区块/未闭合标记；legacy 约定块作用域（块外邮箱不误报、块内非 roster 行邮箱命中、scp 风格 URL 命中）；legacy 非法 roster 行硬失败；repo-local 缺 local user.* 硬失败、global-only 不满足、transition_state 放行、per-commit-c/equivalent 跳过、legacy 无配置跳过；JSONL 全部格式错误用例（非 JSON、空行、缺 `_meta`、错误 format/version、未知字段、缺必填、重复、坏 email、数据行含 `_meta`、文件缺失）；多权威源组合（配置外部 roster + AGENTS 行、AGENTS + override、配置 legacy 路径 + override）；未知 roster format 硬失败；配置自身坏 JSON/未知字段/未知 version 硬失败。

**§6.3/6.4 处置与事件**

- 四条处置端到端：1 交互放行 + 事件；2 阻断 + 事件 + 更新 roster 后重推通过；3 阻断 + 事件 + 改写后重推通过；4 阻断 + 事件。
- reason 采集；reason 含身份细节被脱敏/拒绝；事件块可解析且 schema 校验通过；human 面板显示细节而事件不含；clean pass/结构硬错不输出事件；apd 表格型 decision_log 落库配方示例与校验。

**接口与证据**

- `mechanism.json` 静态校验（字段、carrier 路径、anchor、profile spec_sha256、版本一致性）；`--version`；覆盖边界固定小节存在性检查；conformance 报告逐条款映射且测试可离线复现。

**部署可靠性（CR-0002）**

- dispatcher 转发 `"$@"` + stdin、退出码聚合、迁移/回滚、安全卸载、CRLF/LF、Python 缺失 fail-closed、空格/中文路径、三方 hook（ai-signature-guard）链式执行。

### 4.4 其他实施前置条件

1. 先修 PR #2 测试脚手架环境依赖，并把 15 个用例映射到新测试 ID（其中 T10 反转、T7 增加提示断言、T11 增加结构错误不可绕过断言）。
2. 在 `docs/` 中提供自包含的 `identity-roster-jsonl-v1` schema 说明与配置 schema 说明，作为接口 Slice 1 审核对象。
3. SKILL.md 按配置/legacy 双模式同步；不再要求配置模式写 AGENTS 约定块；补充事件落库与防回泄操作细节；统一调用核心 CLI。
4. apd 集成使用固定 fixture 或 pin commit；apd 侧新增 `author-drift-guard.json` 等改动属于 apd 自身变更控制，不在本 CR 预授权。
5. 本仓库自身 `.git/hooks/pre-push` 为过期 CRLF 快照；实施后重新安装属部署动作，另行确认。

---

## 5. 对 CR §13 十问的逐条回答

1. **是否完整覆盖 issue #3 与 §6？漏项或误读？** 基本覆盖，未发现对 spec 的误读（D1 对 roster 免 baseline 冲突的识别尤其准确）。漏项/留白：§6.1.1 删除 ref 不触发与 §5.4 检查顺序冲突；push-by-URL/path；sha256 零值；§6.2 「允许任意」对 baseline 的豁免未定义；baseline 多 ref 确定性；§6.3 `identity_mechanism` 枚举/过渡态/legacy 行为、约束区识别算法、配置模式策略优先级、roster 格式命名对齐与自包含 schema、`AGENTS.override.md`；§6.4 事件「默认省略」应收紧为无条件省略与 reason 防泄漏；issue #3 事件落库配方与 reason 采集；PR #2 的 env 绕过与允许任意提前退出未列入 §1.3。
2. **是否把 implementation 自主权扩张成 protocol 权威？** 存在风险但可控。`mechanism.json` 是 implementation descriptor；配置文件是机器指针+执法配置，不是治理决策权威（decision_log 仍是权威，建议加 `decision_ref` 并在文档声明指针地位与变更控制）；事件 schema 是 issue #3 明确归实现定的格式。只要文档不重定义 capability 语义、不自称协议认证（conformance 报告措辞为 candidate、交协议侧评审），即不越界。
3. **baseline/roster 语义是否成立？严格实现不可用改实现还是反馈上游？** D1 成立（spec 明文），应坚持严格实现；确认疲劳走上游修订，不得实现静默豁免。D4 tip-author 是保守窄化，方向安全，但需确定性多 ref 规则、文档标注解释差异并向上游澄清；上游若明确为作者集合再调整实现。
4. **Python 核心 + 薄 shim 是否合理？** 在本仓库上下文合理（JSONL/约束区/结构化事件用 shell+grep/sed 风险高，历史已有编码事故）。条件：解释器探测（Windows `python3`/`python`/`py -3`）、UTF-8 输出与 `utf-8-sig` 读取、安装期检查与运行时缺失 fail-closed、零第三方依赖、CI 三平台矩阵、hook 与 skill 共享单一核心实现。
5. **四处置 hook/agent 分工是否足以称 mechanism 行为？** 足以，前提是 hook 对 2/3/4 确定性阻断、对 1 可交互确认并输出事件、绝不在 pre-push 中途改写历史/roster；skill/agent 完成后续动作并登记事件；conformance 证据覆盖四条端到端路径与 SKILL 同步。spec 不要求全部在 hook 内完成。
6. **配置契约能否同时满足 legacy 与 apd JSONL 且不制造多点失步？** 可以，但需补齐 §3.2 的规则（闭集 schema、legacy 无配置行为、配置模式策略优先级、roster 单一来源与多权威硬报错、格式映射 `identity-roster`+v1、自包含 schema 文档、缺失/损坏 fail-closed、`decision_ref` 指针）。否则有第二权威/陈旧指针风险；按上述条件可将风险限制在「陈旧指针 fail-closed」范围。
7. **confirmation event 是否足以落入 decision_log 且默认满足防回泄？** 接近但需修订：disposition 固定四中文闭集值；增加 `confirmation_source`；reason 采集与脱敏；身份细节无条件省略（非默认）；给出 apd 表格型 decision_log 的字段映射/落库配方与测试；披露 tips 在改写/拒绝路径的间接指针风险并考虑省略旧 tips；clean pass/结构硬错不发事件。
8. **dispatcher/installer 是否存在安全风险？** 存在，且现有 `install.sh -u` 无条件 `rm -rf` 与 `install.ps1` 静默打印已确认是现实危险；dispatcher 若不转发 `"$@"` 会破坏依赖 `$1/$2` 的 hook（如 ai-signature-guard），stdin 不转发或退出码吞噬同样破坏既有流程；迁移/卸载需备份、所有权 manifest、校验和、可回滚，不得递归删未知目录。建议拆 CR-0002 单独安全审核。
9. **测试矩阵是否足以作为首个 implementation conformance 证据？** 矩阵方向正确但当前只是要求清单，不是证据；且 PR #2 的 15/15 在隔离全局/系统 Git 配置后不可复现（14/15，T1 空转），说明脚手架环境固定与 fixture 断言是 merge-blocking。需按 §4.3 补全、生成逐条款测试 ID 与结果、固定环境矩阵、离线可复现、绑定 profile spec_sha256 与 mechanism 版本，并纳入负向用例与 apd 固定 fixture。
10. **哪些内容应拆出本 CR？** G7（dispatcher/versioned installer/安全卸载/CRLF 防护/installer 测试）拆为 CR-0002；Slice 0 PR #2 口径收口作为前置；上游澄清作为并行事项；CR-0001 聚焦 §6 语义 + 三项接口 artifact + 测试/证据 + apd fixture 集成。

---

## 6. 审计证据附录

```text
# 分支与提交
git status -sb                         → docs/contract-v2-conformance-cr，clean
git log --oneline --all --graph        → c8e348f（本分支）基于 6d9b997；83484b4（PR #2）基于 6d9b997
git rev-parse main origin/main         → 均为 6d9b9971327c455dbfb174a95848900d10dd2530

# 本地 hook 快照
tr -d '\r' < .git/hooks/pre-push | diff -u <(git show pr-2-review:hooks/pre-push) -   → 无差异
stat .git/hooks/pre-push               → 6830 bytes，CRLF，硬链接计数 2

# PR #2 测试复现
sh tests/run-tests.sh                                                              → 14/15，T4 FAIL
GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=init.defaultBranch GIT_CONFIG_VALUE_0=main sh tests/run-tests.sh → 15/15
# T1 空转验证：other 克隆在默认 master 下无检出（No commits yet on master），推送 HEAD:main 被拒且输出被吞

# 上游 profile hash
sha256sum agents-md-authoring/.../profiles/git-identity-governance.md
→ 4292304f49af43267921d9b57a51295950e6ba03bac6b45d9766dadfffbb7f1c（与 profile.json 一致）

# apd worktree
governance/identity-roster.jsonl：2 行，_meta(format=identity-roster, version=1)+数据行
AGENTS.md：两个 CONSTRAINTS 区块；约定行已是机制+指针自然语言；无 允许身份：行
GIT_GOVERNANCE.md：变更日志表 + 漂移确认事件记录事先声明 + roster 格式规格 v1（闭集 schema）
git status：上述变更位于 feat/contract-v2-consumer 的未提交工作区
```

审计范围限制：本次审计未修改任何源码/规范，未运行任何实现（尚无 Python 实现），未执行 push、PR、issue 评论或远端操作；对 PR #2 的复现仅在临时导出目录进行。

---

## 7. 审计意见效力

本文件是审计意见，不是实施批准，也不是对上游协议的解释裁决。CR-0001 §12 的决策点与本文 §3/§4 的条件是否采纳、由谁实施、何时实施，仍由用户按本仓库变更控制决定；任何 push、PR、issue 评论、合并或远端设置变更需另行明确授权。

---

## 8. 后补勘误（2026-12-22）

### F1 的配置来源措辞修正

本审计 §1.2 将 PR #2 测试结果描述为“依赖全局 `init.defaultBranch=main`”。2026-12-22 复核后应更准确地表述为：**测试依赖 `init.defaultBranch` 配置来源；本机该值来自系统级 Git 配置，不是 user-global 配置。**

复核结果：

- 本机普通执行 PR #2 测试为 15/15，因为系统级配置设置了 `init.defaultBranch=main`；
- 隔离全局与系统 Git 配置后复跑为 14/15，T4 失败；
- T1 空转根因不变。

因此，F1 的核心结论不变且仍然成立：PR #2 的测试脚手架依赖机器 Git 配置，不能作为可复现证据；测试必须显式固定初始分支并隔离全局/系统配置。本勘误只修正配置来源措辞，不改变原审计裁决。
