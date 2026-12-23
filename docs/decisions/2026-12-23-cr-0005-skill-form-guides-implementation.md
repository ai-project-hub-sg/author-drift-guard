# 实施决策记录：CR-0005 技能形态迁移与安装器泛化

| 字段 | 值 |
|---|---|
| 日期 | 2026-12-23 |
| 关联 | [CR-0005](../changes/CR-0005-skill-form-guides.md)、[CR-0004](../changes/CR-0004-agent-ops-disciplines.md)、[GitHub 操作指引](../../skill/agent-github-operations/SKILL.md)、[CJK 编码纪律](../../skill/cjk-encoding-discipline/SKILL.md) |
| 分支 | `feat/cr-0005-skill-form-guides`（基于已同步 main，含 CR-0004 squash merge `b59c4f7`） |
| 性质 | 实施过程记录与证据存档；设计本体见 CR-0005 |

## 0. 实施次序与关键事件

1. 用户裁决方向后，创建分支 `feat/cr-0005-skill-form-guides`；先验证既有 `skill/author-drift-guard/SKILL.md` 能通过 markdown 链接/fence 机器检查（决定可否扩展检查覆盖面）。
2. `git mv` 移动两份指引到技能形态（保留文件历史），补 frontmatter、修正相对链接；更新 AGENTS.md、CR-0004、CR-0004 实施决策记录三处引用。
3. 泛化两个安装器——**此处发生一次严重过程事故并完整恢复**，见 §1 教训记录。
4. 扩展测试（installer 6 个新用例 + markdown 检查覆盖 `skill/**/*.md`），全部跑绿。
5. 本机实跑 `install.ps1` 完成三技能挂载，端到端验证（证据 E3、E4）。
6. 本记录与 CR-0005 成文，全量测试，提交待复审。

## 1. 过程事故与教训（如实记录）

**事故**：泛化安装器前，实施者依赖了会话上下文中早期读取的 `install.ps1` 内容摘要，而该摘要与磁盘真实文件严重不符——真实文件有 PS 5.1 PSModulePath 自保、`-Force` 备份语义、`-Update` 模式、`deploy.py` 委托链等约 230 行复杂逻辑，摘要版本是一个简陋得多的虚构结构。实施者一度按虚构结构整体重写文件，幸而在提交前用 `git diff` 复核变更面时发现大面积无关删除，立即 `git checkout` 恢复，未造成任何损失。

**教训（已吸收为本 CR 后的工作纪律）**：

- 修改任何文件前，必须基于**当前磁盘内容**做精确变换，不依赖会话早期可能失真或过期的记忆；
- 大范围重写后用 `git diff` 复核变更面是必要防线——本次正是这道防线拦截了事故；
- 最终采用的正确做法：逐个精确块替换（每块要求原文唯一匹配，命中计数不为 1 即中止），改动面最小且可验证。

## 2. 实施中的技术决策（记录备查，非用户决策点）

- **D-I1 bash 侧利用动态作用域**：`link_points_to_skill`/`payload_dir_matches` 原就读取全局 `skill_src`；泛化后在逐技能循环内赋值 `skill_src` 即对当前技能生效，函数体零改动——改动面最小且语义等价。ps1 侧无此便利（函数参数显式化更清晰），三个判定函数加 `Src` 参数。
- **D-I2 枚举失败即报错**：`skill/` 下一个技能都没有时两平台均报错退出——这只能意味着仓库结构损坏，静默通过会掩盖问题。
- **D-I3 卸载不再逐技能 `break`**：原单技能实现遇冲突即 `break` 跳过该技能剩余目标；泛化后逐单元继续。严格更少残留部分状态，与「冲突聚合计数末尾统一报错」自洽（已在 CR-0005 §7 声明）。
- **D-I4 技能判据为「目录含 SKILL.md」**：与四个技能库的发现约定一致；排序按名称保证行为确定性。
- **D-I5 枚举位置在参数校验之后、卸载/安装分支之前**：hook-only 操作（`-Repo` 加 `-Uninstall` 等）也会经过枚举——开销可忽略，且结构损坏时宁可早失败。

## 3. 实测证据

### E1：泛化后安装器既有用例全绿（回归）

```
python -m unittest tests.test_installer_hotfix → Ran 18 tests, OK（32.7s，Windows 本机）
```

18/18 既有机例（hook 生命周期、拒绝覆盖第三方 hook、精确副本迁移、外来链接拒绝等）全部通过——证明泛化未破坏单技能语义。注意：这些用例跑的是仓内真实安装器，此时仓内已有 3 个技能——枚举逻辑本身已被隐含 exercising。

### E2：新增多技能用例全绿

```
test_sh_install_mounts_every_repo_skill ... ok
test_sh_uninstall_removes_every_skill_link ... ok
test_sh_conflict_in_one_skill_does_not_block_others ... ok
test_ps_install_mounts_every_repo_skill ... ok
test_ps_uninstall_removes_every_skill_link ... ok
test_ps_conflict_in_one_skill_does_not_block_others ... ok
Ran 24 tests in 36.5s, OK
```

要点：挂载断言对仓内**动态枚举**的全部技能 × 四个技能库逐一验证（当前 3 技能 × 4 库 = 12 挂载点）；冲突隔离用例在 `.agents/skills/author-drift-guard` 预置含文件的实目录，验证安装报错非零退出、冲突物原样保留、**其他两个技能在同一库正常挂载**。

### E3：本机端到端挂载（实机，非测试环境）

```
powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1
→ 12 行 junction 输出（3 技能 × 4 库），全部指向本仓工作区 `skill/` 下对应技能目录，exit 0
```

挂载点清单：`~/.agents/skills`、`%APPDATA%/devin/skills`、`~/.codex/skills`、`~/.claude/skills` 下各有 `agent-github-operations`、`author-drift-guard`、`cjk-encoding-discipline` 三个 junction。

### E4：junction 透视字节级一致性

```
逐挂载点读取 SKILL.md 与仓内 canonical 做 SHA256 比对：12/12 一致
经 junction 路径解析 frontmatter：['description', 'name'] 两键齐全
```

证明：merge 进 main 后 canonical 更新即全部挂载点自动生效，零漂移——junction 机制的设计目标达成。

### E5：markdown 链接机器检查扩展覆盖

`test_interface_artifacts.py` 的链接/fence 检查现覆盖 `skill/**/*.md`；迁移后三份 SKILL.md 的相对链接（技能互引 `../<名字>/SKILL.md`、指向决策记录 `../../docs/decisions/...`）全部通过解析验证；测试全绿。

### E6：frontmatter 可解析性

三份 SKILL.md 的 YAML frontmatter 均解析出 `name`/`description` 两键（pyyaml 实测），description 为单行 plain scalar 无语法风险字符。

## 4. 遗留与边界

- 本机挂载已完成且随 merge 自动保持最新；其他机器需各自跑安装器（机器状态固有属性）。
- 姊妹仓 `ai-signature-guard` 无需任何改动——其会话读本机同一批技能库。
- CR-0004 §7「非 Windows 凭据获取无约定」等既有缺口不受本 CR 影响，原样保留。
