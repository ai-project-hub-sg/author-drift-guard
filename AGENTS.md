# author-drift-guard

> ⚠️ **贡献者身份约定**（Author Identity Policy）
> 记录于 2026-11-22，触发场景：首次 push origin main，检出名单外作者并已统一为当前身份。
> 约定：push 前必须统一作者
> 修改约定请直接编辑本行。

> ⚠️ **AI 署名约定**（AI Signature Policy）
> 记录于 2026-11-22，触发场景：首次 push origin main，检出署名并已剥离。
> 约定：push 前必须剥离署名
> 修改约定请直接编辑本行。

## 项目说明

- 双层守卫：`skill/author-drift-guard/SKILL.md`（agent 行为层）+ `hooks/pre-push`（git 强制层）。
- 文档地图：需要查找或维护项目文档时，先读 [docs/README.md](docs/README.md)；它是当前 canonical 入口，本文件不复制文档清单。
- 场景：同一设备/项目中前后贡献者不同（换 git config、多人共用、cherry-pick、bot 代提交），push 时检出名单外作者即提醒是否知情。
- 合法身份 = 当前 `git config user.name/user.email` + 每行 `允许身份：name <email>`（也可只写 email）。只查 author，不查 committer。
- 安装：`install.ps1`（junction 挂载技能、`-Repo` 装钩子）；`install.sh` 等价。
- 约定解析字段为 `约定：<允许任意贡献者推送|push 前必须统一作者|每次单独询问>`；`允许身份：` 每行一个。修改 SKILL.md 说明文本时勿改动此枚举措辞。

## agent 操作纪律

- 对 GitHub 做任何操作（开 issue/PR、评论、查 CI、merge）前，先读 [skill/agent-github-operations/SKILL.md](skill/agent-github-operations/SKILL.md)：目标身份确认、token 获取顺序与卫生、用前验证、最小 API 路径。
- 把中文等非 ASCII 内容送过任何编码边界（生成脚本、写文件、调 API）前，先读 [skill/cjk-encoding-discipline/SKILL.md](skill/cjk-encoding-discipline/SKILL.md)：CJK 不内联、编码明确的运行时、写后回读校验。
- 临时审计意见放在 `inbox/audits/`；`inbox/` 不纳入 git 跟踪，其中文件不得作为正式开发文档引用。分支开发完成后可删除本 worktree 的 `inbox/`；各 worktree 的 `inbox/` 各自独立管理。

姊妹项目：`../ai-signature-guard`（防 AI 署名泄漏，同一套双层结构）。
