---
name: author-drift-guard
description: 两类场景必读。(1) 在任何会向远端仓库推送提交的 git push 执行前拦截检查——不限 remote 名、不限分支/tag（push origin 任意分支、push 到其他 remote、-u、首次发布、强推、推 tag 均触发，绝非仅 push origin main）：优先调用同一 Python 核心扫描本次 push 新引入提交的 author，结合当前 git config、项目 roster 与 last-push baseline 判断漂移；发现名单外或 baseline 不一致作者时暂停 push，请用户在四条处置闭集中选择，并只把去身份化 confirmation event 按项目授权落入 decision_log。(2) consumer 项目 opt-in/接入/迁移 author-drift-guard，或撰写、修改、审计 AGENTS 贡献者身份约束区（含多源头指导冲突盘点）时：先读 references/consumer-adoption.md 再动手。防止同一设备/项目中前后贡献者不同的提交在不知情下被推到远端；防止下游把身份取值写进约束区等结构硬错误写法。
---

# 贡献者身份漂移守卫（Author Drift Guard）

目的：同一台设备、同一个项目，不同时期可能用不同 git 身份提交（换过 `git config`、多人共用机器、cherry-pick 他人提交、CI/AI bot 代提交）。push 时历史里混着多个作者，用户可能未注意。本 skill 是 agent 行为约定层；本仓库 `hooks/pre-push` + `hooks/author_drift_guard.py` 是 git 强制层。两者应使用同一套 Python 核心语义，agent 不得维护第二套扫描规则。

## 触发时机

**判定标准只有一个：命令是否会向远端仓库推送提交。** 与 remote 名、分支名、是否已设 upstream 无关——绝非只有 `push origin main` 才触发。即将执行以下任一操作时，必须先走完本流程再执行 push，不可跳过：

- `git push` 的任意形态：`push`、`push origin`、`push origin <任意分支>`、`push <其他 remote> <分支>`、`push -u`、`push --all`、`push --mirror`
- 推 tag：`push --tags`、`push origin v1.0`
- 强推 `--force` / `--force-with-lease`；新仓库或新分支的首次 push
- 替用户执行或指导用户执行 push

不触发：`push --delete` / `push origin :<ref>`（只删远端 ref、不推提交，hook 层同样先退出）；`fetch` / `pull` / `commit` 等纯本地操作。

## consumer 接入与约束区撰写

push 拦截之外的第二类场景：consumer 项目首次 opt-in/接入/迁移本工具，或要撰写、修改、审计 AGENTS 贡献者身份约束区。此时必须先读 [references/consumer-adoption.md](references/consumer-adoption.md) 再动手——它是接入契约与撰写指南的唯一详细权威，本文不复制其内容。三条入口性规则：

1. 约束区不写具体身份取值：散文中的 email 形 token 是机器硬错误，即使等于当前 config 也不豁免；
2. contract v2 下 roster 不写进 AGENTS：`允许身份：` 行与声明的 roster 构成多权威硬错误；
3. 多源头指导冲突不得静默任选或混合：先盘点本项目 opt-in 的全部治理来源，发现不一致暂停并询问用户。

## 核心模型

只检查 **author**，不检查 committer。合法作者集合是：

```text
完整当前 git config 身份 ∪ 项目 roster
```

- 当前 `user.name` 或 `user.email` 缺失时，不得拼出残缺身份。
- roster 内身份**不免** baseline；`allow_any` 也不免 baseline。
- baseline 是“上次本机 push 新引入作者中，与本地 reflog writer 精确匹配的 author”；reflog writer 只作过滤证据，不能直接当作 commit author baseline。foreign/cherry-picked author 不因被搬运而进入 baseline；无法可靠判断时按 ambiguous 处理并要求一次人为确认。
- 无 baseline 本身不阻断，但必须输出可见提示；无 baseline + 名单外作者仍要暂停确认。
- git config、author、roster、baseline 都只是漂移检测证据，不能证明物理设备或认证作者。

## 先判模式：配置模式或 legacy fallback

### 配置模式（推荐）

仓库根存在 `author-drift-guard.json` 时：

1. 读取其中的 `identity_mechanism`、`policy`、`roster`、`decision_log`；
2. roster 只认配置声明的位置与格式；
3. 新项目推荐 `identity-roster-jsonl-v1`；`agents-md-legacy-lines` 仅作迁移兼容；
4. 只有 `ask_each_time` 是 conforming policy；`allow_any` / `require_unify` 是 legacy/non-conforming migration modes，虽仍被机器支持，但不得包装成 conforming 配置；
5. legacy `约定：` 行不再参与策略解析；
6. 未声明 roster 却出现被识别的 AGENTS roster 行，或声明 JSONL 后仍有此类行，都属于多权威/未声明 roster 结构硬错误；普通正文中的示例性 `允许身份：` 文本不扫描、不纳入 roster。

接口细节见本仓库 `docs/interfaces/author-drift-guard-config-v1.md`。

### legacy fallback（兼容旧仓库）

没有 `author-drift-guard.json` 时：

- 解析根 `AGENTS.md` / `AGENTS.override.md` 与 nested tracked AGENTS 文件中的 legacy 身份约定块；nested 文件只参与 roster/email hygiene，项目级 policy 只由根文件决定，根 override 仍优先于根 base；
- legacy 身份块没有显式 END 标记；解析边界为下一个加粗约束策略标题、CONSTRAINTS 标记或 Markdown 块结束处，避免把相邻 AI 署名/远端传输等策略块误并入身份块；
- 三枚举仍是 `允许任意贡献者推送` / `push 前必须统一作者` / `每次单独询问`；前两者映射到 non-conforming migration modes，只有 `每次单独询问` 对应 conforming `ask_each_time`；
- legacy 身份块中的 `约定：` 行若不能精确匹配三枚举，会在 scan/check notices 中输出非阻断显式 warning；无有效唯一 policy 时仍按 `ask_each_time` 兜底；
- 每次 push 输出简短、非阻断迁移提示；
- legacy fallback 不是完整 contract v2 配置模式，不得把它包装成完整 conformance。

## 约束区扫描边界

核心会扫描所有 tracked worktree 文件中的 `CONSTRAINTS:BEGIN/END` 标记块；普通文档正文、untracked 普通文档和非 AGENTS 的无标记 legacy 块不扫。无标记 legacy 身份块只按 AGENTS* 兼容路径扫描，且块范围在下一个加粗约束策略标题、CONSTRAINTS 标记或 Markdown 块结束处停止。标记行必须是独立指令行（可选 Markdown `>` 引用前缀）：裸 `CONSTRAINTS:BEGIN` / `CONSTRAINTS:END` 或完整 HTML 注释 `<!-- CONSTRAINTS:BEGIN -->` / `<!-- CONSTRAINTS:END -->`。行内提及、代码字符串中的转义示例不算标记；形似但无法完整解析的指令行 fail-closed。独立指令行即使出现在文档示例或 fenced code 中也会被当作标记，示例应避免写成独立指令行。标记文件不可读、非 UTF-8、二进制、是 symlink 或 realpath 跳出 worktree 时必须 fail-closed，不得静默跳过。

## 扫描方式：必须调用核心 CLI

agent 不得用 grep/sed 或临时 git log 规则复制一套实现。consumer 仓库中核心通常不在 worktree 的 `hooks/` 目录，而是随 hook payload 安装到真实 git hooks 目录；必须先按目标仓库现场解析路径。CR-0002 Slice D 起核心位于 versioned payload 目录；Slice H 时代的扁平安装是 legacy 布局，两者都要识别。能定位核心时，调用：

```bash
hooks_dir=$(git rev-parse --git-path hooks)
core="$hooks_dir/author-drift-guard/author_drift_guard.py"   # Slice D versioned payload 布局
[ -f "$core" ] || core="$hooks_dir/author_drift_guard.py"    # legacy 扁平布局回退
python "$core" scan <remote> <url>
```

`git rev-parse --git-path hooks` 可能返回相对路径；在目标仓库根目录执行时可直接使用。若在子目录或其他 cwd 操作，先解析成绝对路径。示例中的 `python` 只是解释器占位；应按目标机器实际情况使用与 hook 相同的 `python` / `python3` / `py -3` 可用解释器。找不到该核心文件时，agent 只能做行为层提醒，不能声称有机器扫描证据。开发本仓库源码时可用源码路径 `hooks/author_drift_guard.py`，但不得把它当作 consumer 安装路径。

stdin 使用 pre-push 格式：

```text
<local-ref> <local-sha> <remote-ref> <remote-sha>
```

核心会按目标 remote 计算“本次 push 新引入提交”，并输出 JSON 摘要。退出码含义：

- `0`：clean；
- `2`：需要人为确认；
- `1`：结构硬错误或 fail-closed 运行时错误。

如果目标仓库尚未安装 hook/payload，agent 只能做行为层提醒，不能声称有机器强制保障。不要通过环境变量自动应答；生产实现没有也不得有 `AUTHOR_DRIFT_GUARD_ANSWER` 类绕过面。

当 scan 命中后，agent 必须先向用户展示终端细节并获得明确处置与理由；只有在用户已经作出选择后，才可调用核心的 `confirm` 子命令生成 `agent-mediated` confirmation event：

```bash
python "$core" confirm <remote> <url> <disposition> <reason>
```

`confirm` 使用与 scan/check 相同的 pre-push stdin，输出固定 BEGIN/END 事件块；该输出只是待审查 preview，必须先确认 sanitized reason 和整份事件不含身份细节，才能按项目授权落入 decision_log。它不是自动应答接口，不得在用户未明确选择前调用，也不得用来替代 hook 的 interactive-tty 确认。没有 URL 时 `<url>` 传空字符串。

## 命中后的四条处置闭集

命中名单门或 baseline 门时，**不得直接 push**。向用户呈现终端细节，并让用户明确选择：

1. **放行并留痕**：确认后允许本次 push，输出 confirmation event；
2. **加入 roster 后放行**：本次阻断，输出 event 与后续指引；用户/agent 按项目 mutation_policy 更新 roster 后重新 push；
3. **统一改写后重推**：本次阻断，输出 event 与历史改写风险指引；改写后重新 push；
4. **本次不推**：阻断并输出 event。

要求：

- 无 tty 一律阻断，不得静默放行；
- 理由必须非空；
- `require_unify` 下名单外作者是政策硬阻断，不是人为确认路径，不输出 confirmation event；
- clean pass、结构硬错误、政策硬阻断都不输出 confirmation event。

## confirmation event 与防回泄

入库事件只使用核心输出的 BEGIN/END JSON 块。它记录计数、refs、机制版本、baseline 状态 boolean、处置、理由等，**无条件不包含被拒/抹除身份细节**。

- human 终端面板可以显示身份细节，帮助用户判断；interactive-tty 路径把面板写入 tty。不要把面板原样写入 decision_log、issue、PR 或可提交文件。
- `reason` 必须先机器脱敏，再由用户/agent 在入库前预览确认；interactive-tty 路径会展示最终 sanitized reason 并要求显式确认，用户拒绝则重新填写。
- 三个阻断/延迟处置路径默认省略 tips；`放行并留痕` 才可记录 tips。
- `baseline_available` 与 `baseline_ambiguous` 都是必填 boolean；后者只表示证据存在但无法可靠重建，不记录 reflog writer、作者身份或 malformed 行内容。
- remote URL/path、仓库本地路径、commit subject/body、author/committer 细节不得写入事件。
- ref 名本身可能含人名或私有信息；不要额外复制 ref 名之外的上下文。
- 是否把事件写入目标项目 decision_log，必须遵守目标项目授权和 mutation_policy；本 skill 不得擅自修改。

事件接口细节见本仓库 `docs/interfaces/confirmation-event-v1.md`。

## agent 分工边界

可以做：

- push 前调用核心只读 `scan`；
- 把命中详情展示给用户并请求选择；
- 按用户明确选择与目标项目授权，协助更新 roster、改写历史或粘贴 event；
- 提醒用户结构硬错误、迁移提示和覆盖边界。

不得做：

- 不得静默确认或替用户伪造理由；
- 不得使用/发明环境变量绕过确认；
- 不得把 roster 内身份当成免 baseline；
- 不得把 `allow_any` 当成跳过结构检查或 baseline；
- 不得擅自修改目标项目 roster、约束区、decision_log 或 git config；
- 不得宣称本工具能识别物理设备、强制设备绑定或认证作者。

## 覆盖边界

- 只有安装了 hook 的仓库与机器才有 git 强制层；skill 层依赖 agent 遵循，不是机器保证。当前实现以非 bare worktree 为部署模型；bare repository 没有 worktree 配置/roster/约束区快照，核心会 fail-closed。
- `git push --no-verify`、修改 `core.hooksPath`、删除 hook、GitHub 网页端操作、其他机器 push、GUI/libgit2 不执行 hook 的客户端都不在覆盖范围内。
- baseline 来自本机 reflog；首次 push、新 clone、reflog 过期/gc、`core.logAllRefUpdates=false` 时不可用。reflog 无 push transaction id，同一秒独立 push 可能被合并或导致 ambiguous，跨秒写多个 ref 的单个 push 也可能被拆组；reflog 读取失败、有不可解析行或时间戳倒退时也必须按 ambiguous/confirmation 处理，不得静默回退。
- remote-tracking view 陈旧、目标 remote 缺少标准 branch tracking refspec，或 push/fetch URL 无法证明同一目标时，不再信任 remote-tracking negative refs；按全量扫描降级为一次人为确认。
- 笔记本误配为台式机 roster 内身份时，只有 baseline 仍指向笔记本身份才会提示；baseline 缺失或已更新后无法可靠识别。
- 严格“这台设备只能推这个身份”需要 commit signing、server-side pre-receive/CI 或平台权限机制，不是本工具核心能力。
- Python 3 是硬依赖；运行时缺失会 fail-closed 并阻断 push。Windows 上 native Python 只有在 stdout/stderr 呈现真实终端特征时才使用 `CONIN$/CONOUT$`；mintty、输出被捕获或无控制台环境可能被保守视为无 tty 并阻断，agent-mediated 确认路径不受影响。
