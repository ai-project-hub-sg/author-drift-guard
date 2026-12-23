---
name: cjk-encoding-discipline
description: 在把中文等非 ASCII 内容送过任何编码边界（bash heredoc 生成脚本、写文件、调 API/HTTP JSON、控制台输出、进程间管道）之前必读——E1 CJK 不内联进生成的脚本、E2 用编码明确的运行时、E3 写后回读校验。防止中文标题/正文 mojibake 乱码，损坏是概率性的，依赖默认编码即不可信。
---

# CJK 内容编码纪律：每个边界显式声明

> **适用范围**：agent 在本机产生、搬运、提交任何含中文等非 ASCII 内容时——生成脚本、写文件、调 API、控制台输出。与具体平台或服务无关。
> **什么时候必读**：会话中第一次要把非 ASCII 内容送过任何编码边界之前。血泪背景见 [issue #10](https://github.com/ai-project-hub-sg/author-drift-guard/issues/10)：2026-12-23 创建 issue #9 时中文标题乱码事故的完整复盘。
> **不包含什么**：GitHub 操作的身份确认与 token 使用是独立主题，见 [agent-github-operations](../agent-github-operations/SKILL.md)。

## 0. 三条纪律速查

- **E1（CJK 不内联进生成的脚本）**：非 ASCII 内容一律写入 UTF-8 文件，由执行脚本显式按 UTF-8 读入；脚本里的字符串字面量只允许 ASCII（§3.1）。
- **E2（用编码明确的运行时）**：构造编码敏感的字节时优先用 Python（`json.dumps(...).encode('utf-8')` 无歧义）；PowerShell 5.1 脚本若必须含 CJK 字面量，文件必须写成 UTF-8 带 BOM（§3.2）。
- **E3（写后回读校验）**：内容落地后立即回读比对关键字符，不一致当场修复——把乱码从「用户发现」前移为「agent 自查」（§3.3）。

## 1. 问题机制：编码边界链

非 ASCII 内容从 agent 到最终落点，要跨过一连串编码边界：

```text
bash heredoc/管道(字节原样) → 脚本文件(解释器按 locale 猜解码)
→ 进程内字符串 → 目标编码(JSON/UTF-8/文件字节) → 落点
```

**任何一环依赖默认编码，内容就有概率损坏**，因为默认编码在 Windows 上随系统语言、运行时版本、有无 BOM 而变化：PowerShell 5.1 把无 BOM 脚本按系统 ANSI（中文 Windows 是 cp936）解码；Python 的 `open()` 默认编码随 locale；cmd 控制台代码页又是另一套。同一操作在本机与 CI、会话与会话之间表现不一致——这正是它危险的原因：不是必现，而是概率性损坏，难以察觉，等用户看到时已经污染了落点。

深层问题不是某一个工具，而是**多编码边界拼接缺乏纪律**。纪律的核心思想只有一句：内容每跨过一个边界，该边界的编码都必须显式声明，绝不依赖默认值。

## 2. 事故与正面案例

三个已核实的实例，同属一类问题：

1. **issue #9 标题乱码事故**（2026-12-23，反面）：agent 用 bash heredoc 生成 PowerShell 脚本，文件为 UTF-8 无 BOM；PowerShell 5.1 按 cp936 解码；标题中文以字符串字面量内联在脚本里，解码阶段即变成不可逆 mojibake（部分字节序列在 cp936 无定义，无法无损还原），创建出的 issue 标题乱码，事后 PATCH 修复。同一会话的正文幸存——因为它是用 `[IO.File]::ReadAllText(..., UTF8)` 显式按 UTF-8 读入的。乱码与否完全取决于每个边界是否显式声明，与内容本身无关。
2. **install.ps1 的 BOM 实践**（本仓库，正面）：本仓库 `install.ps1` 含大量中文注释，文件写成 UTF-8 **带 BOM**，PowerShell 5.1 据此正确按 UTF-8 解码（commit `ce2d754` 修的就是这类坑）。这是 E2 的既有实例。
3. **CI 的 PYTHONUTF8**（CR-0003，正面）：GitHub Actions windows runner 是 en-US 镜像，重定向管道下 Python stdio 默认编码是 cp1252，无法编码测试输出中的中文，会制造与产品无关的假红；工作流设 `PYTHONUTF8=1` 让 stdio 编码跨平台确定。这是「显示/输出边界也要显式声明」的实例。

## 3. 三条纪律详述

### 3.1 E1：CJK 不内联进生成的脚本

含非 ASCII 的内容（标题、正文、评论、文档片段）一律不写成生成脚本里的字符串字面量；生成脚本的字符串字面量只允许 ASCII。

做法：

1. 先用能控制编码的写入工具把内容写成 UTF-8 文件（写入侧显式声明 UTF-8）；
2. 脚本里显式按 UTF-8 读入——Python 用 `open(p, encoding='utf-8')`，PowerShell 用 `[IO.File]::ReadAllText($p, [Text.Encoding]::UTF8)`；
3. 内容在脚本内只做字节/字符串搬运，不再经过任何默认编码的转换。

原因：bash heredoc 虽按字节原样写文件，但写出的文件无 BOM；解释器读脚本时按 locale 猜编码——内容一旦在解码阶段损坏，之后的编码再正确也无法挽回。把内容移出字面量，就拆掉了「脚本文件编码」这个最不可控的边界。

### 3.2 E2：用编码明确的运行时做编码敏感操作

构造要发送/写入的字节时，优先用 Python：`json.dumps(payload, ensure_ascii=False).encode('utf-8')` 得到的字节没有任何歧义，直接作为 HTTP body 或文件内容。

PowerShell 5.1 脚本若实在必须含 CJK 字面量（例如 install.ps1 这种交付给用户的脚本），脚本文件必须写成 UTF-8 **带 BOM**——BOM 是 5.1 唯一可靠的编码信号。但正确做法是回到 E1，尽量不制造这种情况：生成物是一次性脚本时没有理由内联 CJK。

其他显式化手段：Python 用 `-X utf8` 或 `sys.stdout.reconfigure(encoding='utf-8')` 固定 stdio；写文件永远显式 `encoding='utf-8'`；调用外部进程传中文参数时先确认子进程的输入编码约定。

### 3.3 E3：写后回读校验

内容落地后立即回读，比对关键字符：

- **API 写入**（开 issue/PR/评论、改标题正文）：POST/PATCH 后立即 GET 回读，抽查标题首尾若干字符与正文关键短语；发现乱码当场 PATCH 修复并再次回读确认。
- **文件写入**：写完后用显式 UTF-8 重新读入，抽查关键字符。
- 比对不必全文 diff，首尾字符加关键短语足够暴露 mojibake——乱码很少只坏中间而保留首尾。

这条纪律把乱码的发现时点从「用户看到」前移为「agent 自查」，成本是一次额外的读操作。

## 4. 显示乱码不等于数据乱码

Windows 控制台与 Python stdout 的默认编码（cp936/cp1252）经常把正确的 UTF-8 数据显示成乱码——那是**显示层**问题，数据本身没坏。两个方向都不要搞反：

- 判定数据是否损坏，以「显式 UTF-8 路径回读」为准（写入 UTF-8 文件后用 UTF-8 阅读器查看，或 API GET 回读后在 UTF-8 上下文里比对），不要凭控制台肉眼表现下结论。
- 更不要对没坏的数据做「修复」——把正确的 UTF-8 当 cp936 乱码去「修」，会真正损坏数据。
- 排查时先用 `-X utf8` 或显式写文件排除显示层噪音，再判断数据层。

## 5. 常见编码边界检查表

| 边界 | 默认行为（危险） | 正确做法 |
|---|---|---|
| bash heredoc 写脚本文件 | 字节原样写出，无 BOM | 文件内只放 ASCII；CJK 内容走 E1 的 UTF-8 数据文件 |
| PowerShell 5.1 读脚本文件 | 无 BOM 按系统 ANSI（cp936）解码 | 带 BOM 写 UTF-8；或根本不内联 CJK（E1） |
| Python `open()` 读/写文件 | 默认编码随 locale（中文 Windows 是 cp936） | 永远显式 `encoding='utf-8'` |
| Python stdout/控制台 | cp936/cp1252，非 ASCII 可能报错或乱码 | `-X utf8` 或 reconfigure；重要输出写 UTF-8 文件 |
| HTTP JSON body | 必须 UTF-8 字节 | `json.dumps(...).encode('utf-8')`（E2） |
| 进程间传参/管道 | 随控制台代码页 | 避免经管道搬 CJK；改用 UTF-8 文件交接 |

表中没有列出的边界（新工具、新运行时）按同一条原则处理：先查清默认编码，凡默认即不可信，显式声明后才允许内容通过。

## 6. 已验证样本

本纪律的机制链与三条纪律源自 2026-12-23 issue #9 标题乱码事故的复盘（[issue #10](https://github.com/ai-project-hub-sg/author-drift-guard/issues/10) 已核实机制链），install.ps1 BOM 与 CI PYTHONUTF8 两个正面实例均可在本仓库现状中直接核对；实施过程证据见 [CR-0004 实施决策记录](../../docs/decisions/2026-12-23-cr-0004-agent-ops-disciplines-implementation.md)。
