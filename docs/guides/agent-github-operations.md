# Agent GitHub 操作指引：身份确认、token 卫生与 API 路径

> **适用范围**：任何需要在本机对 GitHub 执行操作的 agent 会话——开 issue/PR、改标题或正文、评论、查 CI 状态、merge 等。
> **什么时候必读**：会话中第一次要调 GitHub API 或 gh CLI 之前，整份读完再动手。本指引的存在理由是：认证的坑每个新会话都会重踩一遍（复盘见 [issue #9](https://github.com/ai-project-hub-sg/author-drift-guard/issues/9)），读完本文档可以一次绕开。
> **不包含什么**：中文等非 ASCII 内容跨编码边界的纪律是独立主题，见 [cjk-encoding-discipline.md](cjk-encoding-discipline.md)；本文只在写操作处引用它。

## 0. 速查清单

1. **定身份**：确认操作应归属的 GitHub 账号（通常是仓库 owner），拿不准就问用户（§1）。
2. **取 token**：按 fallback 顺序获取；禁止静默使用来路不对的凭据（§2）。
3. **守卫生**：token 只在内存，绝不打印、绝不落盘、绝不贴进对话（§3）。
4. **验身份**：`GET /user` 比对 login，验仓库 permissions；不一致就停下来问用户（§4）。
5. **执行操作**：最小 API 路径表见 §5；写操作先确认用户授权（§6）；body 含中文等非 ASCII 内容时先读[编码纪律文档](cjk-encoding-discipline.md)。
6. **回读校验**：写操作后立即回读比对——这是编码纪律文档 E3 的要求，对 GitHub 写操作同样适用。

## 1. 先确定目标账号身份

GitHub 上每个 issue、PR、评论都带作者身份，用错账号会把操作记到别人名下，事后无法无损转移。动手前先回答：这次操作应该记在哪个账号名下？

- 通常是**仓库 owner**：`git remote get-url origin`，看路径里的 owner 部分。本仓库 owner 是 `ai-project-hub-sg`。
- fork、组织仓库、多账号共用的场景可能不显然——**拿不准就先问用户**，不要猜。
- 确认后的目标身份是后面所有验证的对照基准。

## 2. 获取认证的 fallback 顺序

按顺序尝试，命中即用；无论哪一级命中，§4 的身份验证都不可省。

1. **gh CLI**：`gh` 存在则用 `gh auth token` 取 token。注意 gh 登录的账号未必是目标身份，所以验证步骤不能跳。本机事实上没有安装 gh CLI，不要假设它存在。
2. **Windows 凭据管理器 generic credential**：按账号别名命名的条目。约定：每个 GitHub 账号一个别名，本仓库 owner 账号 `ai-project-hub-sg` 对应别名 `github-ai`。用 CredRead（Win32 P/Invoke）读取，参考实现见 §7。credential blob 通常是 UTF-16-LE（generic credential 的标准写入形态），按 §7 的探测逻辑解码。
3. **两级都不可用 → 停下来问用户**。不要自行发明其他凭据来源。

**禁止事项**：

- **禁止静默使用 Git Credential Manager 维护的 `git:https://github.com` 条目**：它属于 GCM 最近登录的账号——本机上它是另一个个人账号，对本仓库只有只读权限。直接拿来开 PR 会把操作记到错误身份下，且写操作会因权限不足莫名失败。
- **禁止枚举本机无关凭据条目**：需要用哪个别名就只读哪个，不做全量列表。
- **SSH 与 API 是两条通道**：git push 走 SSH（host alias 加 key），REST API 只认 token；SSH key 不能用于 API，不要尝试转换或复用。

非 Windows 平台：上述凭据约定是 Windows 机制；Linux/macOS 上 gh CLI 不可用时就问用户，不要临时发明凭据来源。

## 3. token 卫生规则

- token 只存在于内存，仅存活于本次操作过程。
- **绝不打印**：不 echo、不写日志、不贴进对话、issue、PR、commit。注意异常对象和调试输出可能携带请求头——打印前先确认不含凭据。
- **绝不落盘**：不写入任何文件，包括生成的脚本。生成的脚本需要用 token 时，让脚本自己在运行时 CredRead（§7 的模式），而不是把 token 嵌进脚本文本。
- **用完即弃**：变量随作用域结束即失效，不做持久化，不写入 shell 环境给其他进程继承。

## 4. 用前验证：身份与权限

拿到 token 后、任何操作前：

1. `GET /user`：响应的 `login` 必须等于 §1 确定的目标身份。不一致——停止，向用户报告实际 login 并询问处置。
2. `GET /repos/{owner}/{repo}`：响应中的 `permissions` 对象（token 持有者是仓库协作者时返回）。写操作需要 `push` 为 true；权限不足或字段缺失——停止并问用户。
3. token 可能过期、被撤销、属于错误账号或 scope 不足。验证失败时按「问用户」处理，不要自行降级、换凭据重试或绕过。

## 5. 常用操作的最小 API 路径

所有请求必须带以下头部（`User-Agent` 是 GitHub 硬性要求，缺失会被拒绝）：

```text
Authorization: Bearer {token}
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2022-11-28
User-Agent: {any-nonempty-string}
```

| 操作 | 方法与路径 | 备注 |
|---|---|---|
| 验证身份 | `GET /user` | 比对 login（§4） |
| 查仓库权限 | `GET /repos/{owner}/{repo}` | 响应含 permissions 对象 |
| 开 issue | `POST /repos/{owner}/{repo}/issues` | body 字段 title、body |
| 改 issue | `PATCH /repos/{owner}/{repo}/issues/{n}` | 修标题、改正文同路径 |
| 开 PR | `POST /repos/{owner}/{repo}/pulls` | body 字段 title、head、base、body |
| 查 PR | `GET /repos/{owner}/{repo}/pulls/{n}` | merge 状态看 merged_at |
| merge PR | `PUT /repos/{owner}/{repo}/pulls/{n}/merge` | **需用户明确授权**；squash 用 merge_method 字段 |
| 查 workflow run | `GET /repos/{owner}/{repo}/actions/runs` | 可按 branch、head_sha、event 过滤 |
| 查 run 的 job | `GET /repos/{owner}/{repo}/actions/runs/{run_id}/jobs` | 看各 job conclusion |
| 查 commit 的 check | `GET /repos/{owner}/{repo}/commits/{ref}/check-runs` | PR 页面底部同款状态 |

列表端点默认分页 30 条，用 `per_page` 调整。rate limit 对未认证请求极紧（每 IP 每小时 60 次），认证后宽裕得多——这也是不要裸调 API 的原因之一。写操作 body 若含中文等非 ASCII 内容，怎么构造字节、怎么回读校验，遵守[编码纪律文档](cjk-encoding-discipline.md)，本文不重复其规则。

## 6. 授权边界提醒

技术上能调通 API 不等于有权操作。本仓库治理惯例：merge、release、issue 评论、跨仓修改、force push、删除分支、重装 hook 都需要用户逐项明确授权；push 与开 PR 按各 CR 的授权范围执行。拿不准时只做只读调用，把想做的写操作清单报给用户等答复。

## 7. 参考实现：CredRead 加身份验证（纯 ASCII）

```python
import ctypes, ctypes.wintypes as wt, json, urllib.request

class CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ('Flags', wt.DWORD), ('Type', wt.DWORD), ('TargetName', wt.LPWSTR),
        ('Comment', wt.LPWSTR), ('LastWritten', wt.FILETIME),
        ('CredentialBlobSize', wt.DWORD), ('CredentialBlob', ctypes.POINTER(ctypes.c_byte)),
        ('Persist', wt.DWORD), ('AttributeCount', wt.DWORD), ('Attributes', ctypes.c_void_p),
        ('TargetAlias', wt.LPWSTR), ('UserName', wt.LPWSTR),
    ]

def read_cred_blob(alias):
    advapi32 = ctypes.windll.advapi32
    pcred = ctypes.POINTER(CREDENTIAL)()
    if not advapi32.CredReadW(alias, 1, 0, ctypes.byref(pcred)):
        return None
    try:
        blob = ctypes.string_at(pcred.contents.CredentialBlob,
                                pcred.contents.CredentialBlobSize)
    finally:
        advapi32.CredFree(pcred)
    # generic credential blobs are usually UTF-16-LE; ASCII text stored as
    # UTF-16 has a zero byte after every character. detect, then decode.
    if len(blob) >= 4 and blob[1] == 0 and blob[3] == 0:
        return blob.decode('utf-16-le').rstrip('\x00')
    return blob.decode('utf-8').rstrip('\x00')

def gh_get(path, pat):
    req = urllib.request.Request(
        'https://api.github.com' + path,
        headers={'Authorization': 'Bearer ' + pat,
                 'User-Agent': 'agent-github-ops',
                 'Accept': 'application/vnd.github+json',
                 'X-GitHub-Api-Version': '2022-11-28'})
    return json.load(urllib.request.urlopen(req))

# usage: read the alias, then verify identity before anything else.
pat = read_cred_blob('github-ai')
if pat is None:
    raise SystemExit('credential alias not found; stop and ask the user')
login = gh_get('/user', pat)['login']
assert login == 'ai-project-hub-sg', 'wrong identity; stop and ask the user'
```

写操作（POST/PATCH）用同一套头部，body 的字节构造方式遵守编码纪律文档的 E2。PowerShell 等价物可用同样的 Win32 P/Invoke 声明 CredRead——无论用哪种语言，凭据值都不出现在脚本文本里。

## 8. 已验证样本

本指引的全部关键路径——CredRead 读取、`/user` 身份验证、仓库 permissions、`actions/runs`、`check-runs`、`jobs`——于 2026-12-23 在本机实测通过，环境与输出证据见 [CR-0004 实施决策记录](../decisions/2026-12-23-cr-0004-agent-ops-disciplines-implementation.md)。
