# CR-0003：GitHub Actions CI 测试工作流

| 字段 | 值 |
|---|---|
| 状态 | 已在 `feat/cr-0003-ci-test-workflow` 分支实施完毕，两平台 CI 全绿（证据见实施决策记录），**待用户复审** |
| 日期 | 2026-12-23 |
| 来源 | [issue #7](https://github.com/ai-project-hub-sg/author-drift-guard/issues/7)（CI: GitHub Actions 测试工作流——背景、目标与设计约束） |
| 变更类型 | 仓库基础设施（持续集成），不触碰产品运行时语义 |
| 审核门 | 用户复审 PR；merge 需另行授权 |
| 当前授权 | issue #7 实施提示（分支实现 → 本地跑绿 → push 开 PR 走审核流程）+ 用户会话指示「直接开一个 PR 来进行 CI 测试」；**不授权** merge、release、issue 评论、跨仓修改、force push、删除分支、重新安装本仓库 hook |

## 0. 一分钟速览

本 CR 为仓库引入 GitHub Actions 测试工作流：每次 push 到 main 与每个 PR 自动跑完整 unittest 套件，结果在 PR 页面可见。此前 PR #5/#6 的测试证据（161/161）只有开发者本机手动跑绿，reviewer 无法独立复现，Linux/macOS 行为退化无任何保障——而本仓库是安全工具，自身部署语义缺乏持续验证与治理定位不符（issue #7 背景）。

关键设计定案（细节见 §3，决策点见 §5）：

1. **matrix（构建矩阵）双平台**：windows-latest + ubuntu-latest 都进 matrix，ubuntu 允许平台相关用例按既有 `skipUnless` 语义跳过（issue 建议的方案 a）；最终定案以实测证据为准，记录于实施决策记录。
2. **单一 Python 3.12**：只做 OS 矩阵，不做 Python 版本矩阵（超出 issue 范围，留作后续决策点）。
3. **工作流纯测试**：`permissions: contents: read`，无秘密、不推送、无任何写操作。
4. **LF 靠 `.gitattributes` 保证 + 独立验证步骤兜底**：不改 git config；checkout 后 shell 文件含 CR 则响亮失败。

需要用户决定：**复审本 PR**。用户未明确复审通过前，agent 不做任何远端写操作之外的进一步动作；不 merge。

阅读提示：实施过程中的实测证据（含 CI 首轮暴露的预存缺陷）记录在 [2026-12-23 CR-0003 实施决策记录](../decisions/2026-12-23-cr-0003-ci-workflow-implementation.md)，本 CR 只写设计本体。

## 1. 背景与现状事实

以下均为【已核实】（证据：本仓库文件与本地实跑）：

- 测试入口 `python -m unittest discover -s tests`（根目录执行），纯 stdlib unittest，无 pytest 或任何第三方依赖。
- 本地（Windows + Python 3.14）全套件基线：161/161 通过，约 123 秒（2026-12-23 本分支实施前实跑）。
- 套件内建平台 gate：`test_deploy.py` 的 dispatcher 机制用例靠 `shutil.which("bash")` gate；`test_installer_hotfix.py` 的 PS 安装器用例靠 `powershell + os.name == "nt"` gate，非 Windows 自动跳过。
- e2e 用例在临时目录建真实 git 仓库并对本地 bare remote 执行 push，不触网、不需要凭据。
- 仓库 `.gitattributes` 已对 `*.sh`、`hooks/pre-push`、`hooks/dispatcher`、`hooks/chain-entry` 强制 `eol=lf`，该 attribute 优先于 runner 的 `core.autocrlf` 设置。
- runner 事实：windows-latest / ubuntu-latest 均预装 git（Windows 含 Git Bash）；`actions/setup-python` 可安装 Python 3.12。【已核实】（GitHub 公开文档）

## 2. 目标与非目标

### 2.1 目标（对应 issue #7 验收标准）

- G1：`.github/workflows/` 下新增工作流，触发器覆盖 push 到 main 与 pull_request。
- G2：windows-latest 跑通完整套件，与本机 161/161 对齐；个别环境差异 skip 允许，但 skip 原因必须在日志可见。
- G3：ubuntu-latest 进入 matrix（方案 a），平台相关用例按既有 gate 语义跳过；最终取舍以实测定案并记录理由。
- G4：失败时 job 红、PR 页面可见；全套时长不超过约 10 分钟。
- G5：工作流不含秘密、不推送、不做任何写操作。
- G6：设计决策按仓库治理惯例记录（本 CR + 实施决策记录）。

### 2.2 非目标

- 不把 CI 设为 required status check（属仓库设置变更，issue 明确排除）。
- 不引入任何 pip 依赖或测试框架迁移。
- 不做 Python 版本矩阵、macOS 矩阵、lint/类型检查等额外 gate（均可另开 CR）。
- 不 merge 自己的 PR；merge 需用户另行授权。
- 不为让 CI 绿而删除或弱化任何测试用例（issue 硬约束）。

## 3. 工作流设计（第二层：实施细节）

文件：`.github/workflows/tests.yml`，单 job `unittest`，matrix 双平台。

```text
触发:  push(branches: main) + pull_request
权限:  permissions: contents: read   (最低只读;GITHUB_TOKEN 不做任何写)
并发:  concurrency group=workflow+ref, cancel-in-progress=true
矩阵:  os = [windows-latest, ubuntu-latest], fail-fast: false
环境:  PYTHONUTF8=1
步骤:  checkout@v4 → setup-python@v5(3.12) → LF 验证 → python -m unittest discover -s tests -v
超时:  timeout-minutes: 15(安全网;本地套件约 2~3 分钟)
```

逐项要点：

1. **fail-fast: false**：一个平台红不取消另一个平台——两平台完整结果都是证据。
2. **`-v` verbose**：unittest 非 verbose 输出把 skip 压缩成单个 `s` 字符；verbose 逐条打印用例与跳过原因，满足 G2 的「skip 原因必须在日志可见」。
3. **LF 验证步骤**（第二层细节）：用 python 逐字节检查 `hooks/dispatcher`、`hooks/chain-entry`、`hooks/pre-push`、`install.sh` 不含 `\r`，含则退出非零。它是**独立验证**而非配置——LF 正确性的真正机制是 `.gitattributes` 的 `eol=lf`（attribute 优先于 autocrlf）；验证步骤只在机制失效时响亮报警。`shell: bash` 指定后两平台用同一 shell 执行（Windows 上是 Git Bash），消除 pwsh/bash 语法分歧。
4. **PYTHONUTF8=1**：runner 是 en-US 镜像而非开发机的 cp936——重定向管道下 Python stdio 默认编码在 windows-latest 上是 cp1252，无法编码套件 verbose 输出中的中文 docstring 与中文断言消息，会制造与产品无关的假红。UTF-8 模式让 stdio 编码跨平台确定。产品自身（deploy.py 与 hook 核心）本已 reconfigure 自身 stdio 为 UTF-8，该变量不改变被测产品行为，只稳定测试线束（test harness）输出。【已核实】（CPython 文档：PEP 540；runner 镜像为 en-US）
5. **concurrency cancel-in-progress**：同一 ref 新 push 取代排队中的旧运行，省 runner 时间；每组按 ref 隔离，main 与 PR 互不取消。

## 4. issue #7 设计约束逐条核对

| # | issue 约束 | 本设计处置 |
|---|---|---|
| 1 | junction/symlink 行为差异是真实测试目标，不得删用例 | 不删不改任何用例；若 ubuntu 暴露测试自身平台分流缺失，补分流而非删例；若是产品缺陷，修复产品并记录 |
| 2 | ubuntu matrix 取舍需实测定案 | 初值方案 a（双平台）；实测证据与最终定案记录于实施决策记录 |
| 3 | checkout 必须保证 shell 文件 LF | `.gitattributes` 已有 `eol=lf`；另加独立验证步骤兜底，不依赖 runner git config |
| 4 | 中文输出编码 | PYTHONUTF8=1；注意 issue 的「runner 与本地一致 cp936」假设不成立（runner 是 en-US 镜像），该变量正是为此而设 |
| 5 | 不引入额外依赖 | 无 pip install；只用 stdlib unittest 与 GitHub 官方 action（checkout/setup-python） |
| 6 | required check 不在范围 | 未触碰任何仓库设置 |

## 5. 决策点（实施中定案，证据见实施决策记录）

| id | 决策点 | 定案 |
|---|---|---|
| C3-D1（ubuntu matrix 取舍） | issue 方案 (a) 双平台 / (b) 仅 windows / (c) ubuntu 核心子集 | **已定案 (a) 双平台**，实测证据与理由见实施决策记录 §6 |
| C3-D2（Python 版本） | 单一 3.12 / 版本矩阵 / 地板版本 3.8 | **单一 3.12**；版本矩阵超出 issue 范围，留作后续决策点 |
| C3-D3（skip 可见性） | verbose 或默认输出 | **`-v`**，skip 原因逐条可见 |
| C3-D4（LF 保障机制） | 依赖 .gitattributes / 显式 git config / 验证步骤 | **attribute 为机制 + 验证步骤兜底**，不改 git config |
| C3-D5（权限面） | 默认权限 / 最小权限 | **`permissions: contents: read`**；workflow 内零写操作、零秘密 |
| C3-D6（stdio 编码） | 不设环境变量 / PYTHONUTF8=1 | **PYTHONUTF8=1**（理由见 §3 第 4 条） |

## 6. 验证设计

- 本地基线：实施前 main 上 `python -m unittest discover -s tests` 161/161 通过（约 123 秒）【已核实】。
- 工作流 YAML：本地解析校验结构、逐字段核对触发器/权限/矩阵；LF 验证步骤的嵌入脚本按 GitHub Actions 执行方式（写成临时脚本以 bash 执行）本地预跑通过【已核实】。
- PR 即测试床：本 PR 自身触发首轮 CI，ubuntu/windows 结果直接成为 C3-D1 定案证据；若暴露预存产品缺陷（静态分析已预测一处，见实施决策记录 §3），按「修产品不删用例」处置并记录。
- `tests/test_interface_artifacts.py` 的 markdown 链接/fence 检查覆盖本 CR 与决策记录，本地跑绿后才会 push。

## 7. 风险与残余缺口

- 【未验证】ubuntu 上全套件行为此前从未实测；首轮 CI 可能暴露超出静态预测的平台问题——这正是本 CR 要建立的保障，迭代修复属于预期流程。
- 【已核实】macOS 仍无覆盖（issue 未要求）；dispatcher 的 macOS bash 3.2 语义无保障，留作后续决策点。
- CI 绿不等于上游协议侧认证或第三方审计，coverage boundary 不变。
