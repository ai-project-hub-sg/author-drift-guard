# author-drift-guard 安装脚本
# 用法:
#   .\install.ps1                              # 仅挂载技能到各 agent 技能库（junction，免复制）
#   .\install.ps1 -Repo <path>                 # 挂载技能并把 pre-push dispatcher+payload 装入该仓库
#   .\install.ps1 -Repo <path> -MigrateExisting  # 显式同意把既有第三方 pre-push 迁移为 pre-push.d/99-existing
#   .\install.ps1 -Repo <path> -Update         # 原子更新该仓库内已安装的 payload 与入口
#   .\install.ps1 -Repo <path> -Status         # 报告该仓库安装状态与版本一致性
#   .\install.ps1 -Repo <path> -Uninstall      # 从该仓库卸载 hook（恢复迁移的第三方 hook）
#   .\install.ps1 -Uninstall                   # 移除各技能库挂载点（不动任何仓库 hook）
#   .\install.ps1 -Force                       # 冲突/被修改组件先备份再重建（不删除原内容）
[CmdletBinding()]
param(
    [string]$Repo = '',
    [switch]$Uninstall,
    [switch]$Force,
    [switch]$MigrateExisting,
    [switch]$Update,
    [switch]$Status
)
$ErrorActionPreference = 'Stop'

# Windows PowerShell 5.1 自保:当本进程继承 pwsh 7 会话的环境启动时(典型场景:
# 用户从 pwsh 终端调用 powershell -File install.ps1;CI windows runner 的默认 shell 即 pwsh),
# PSModulePath 被 prepend PS7 模块路径,5.1 自动加载按序命中不兼容的 PS7 模块清单,
# Get-FileHash 等 Utility cmdlet 报 not recognized(PowerShell/PowerShell#24630 已记录该干涉)。
# 剥除组件名为 PowerShell 的 PS7 路径项(保留 WindowsPowerShell 与用户自定义路径),
# 并确保 $PSHOME\Modules 在场;仅本进程内生效,不影响外部。
if ($PSVersionTable.PSVersion.Major -lt 7) {
    $cleanEntries = @($env:PSModulePath -split ';' | Where-Object {
        $_ -and $_ -notmatch '(?i)(^|[\\/])PowerShell([\\/]|$)'
    })
    $pshomeModules = Join-Path $PSHOME 'Modules'
    if ($cleanEntries -notcontains $pshomeModules) { $cleanEntries = @($pshomeModules) + $cleanEntries }
    $env:PSModulePath = $cleanEntries -join ';'
}
$project   = Split-Path -Parent $MyInvocation.MyCommand.Path
# 枚举 skill/ 下所有含 SKILL.md 的子目录：本仓除 author-drift-guard 外还携带机器级通用技能，
# 全部经 junction 挂载生效；新增技能只需放进 skill/<名字>/，无需改动本脚本。
$skillRoot = Join-Path $project 'skill'
$skillNames = @(Get-ChildItem -LiteralPath $skillRoot -Directory -Force |
    Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'SKILL.md') -PathType Leaf } |
    Sort-Object -Property Name |
    ForEach-Object { $_.Name })
if ($skillNames.Count -eq 0) { throw "未找到任何技能（$skillRoot 下没有含 SKILL.md 的子目录）" }
$skillLibs = @(
    "$env:USERPROFILE\.agents\skills",
    "$env:APPDATA\devin\skills",
    "$env:USERPROFILE\.codex\skills",
    "$env:USERPROFILE\.claude\skills"
)
# 单元 = 一个技能 x 一个技能库；挂载/卸载逐单元处理，冲突聚合计数、末尾统一报错。
$skillUnits = @()
foreach ($n in $skillNames) {
    $src = Join-Path $skillRoot $n
    foreach ($lib in $skillLibs) {
        $skillUnits += [pscustomobject]@{ Name = $n; Src = $src; Target = (Join-Path $lib $n) }
    }
}


function Write-InstallError([string]$Message) {
    [Console]::Error.WriteLine("error: $Message")
}

function Backup-Path([string]$Path) {
    $stamp = Get-Date -Format 'yyyyMMddHHmmss'
    $candidate = "$Path.author-drift-guard-backup-$stamp"
    $i = 0
    while (Test-Path -LiteralPath $candidate) {
        $i += 1
        $candidate = "$Path.author-drift-guard-backup-$stamp-$i"
    }
    return $candidate
}

function Move-ToBackup([string]$Path) {
    $backup = Backup-Path $Path
    Move-Item -LiteralPath $Path -Destination $backup
    Write-Output "backup: $Path -> $backup"
}

function ConvertTo-NormalizedPathText([string]$Path) {
    return ([System.IO.Path]::GetFullPath($Path)).TrimEnd([char[]]@([char]92, [char]47)).ToLowerInvariant()
}

function Test-LinkPointsToSkill([string]$Path, [string]$Src) {
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.LinkType) { return $false }
    $target = $item.Target
    if ($target -is [array]) { $target = $target[0] }
    if (-not $target) { return $false }
    try {
        return (ConvertTo-NormalizedPathText $target) -eq (ConvertTo-NormalizedPathText $Src)
    }
    catch {
        return $false
    }
}

function Get-PayloadEntries([string]$Root) {
    $rootNorm = (Get-Item -LiteralPath $Root -Force).FullName
    return @(Get-ChildItem -LiteralPath $Root -Recurse -Force | ForEach-Object {
        [pscustomobject]@{
            Relative = $_.FullName.Substring($rootNorm.Length).TrimStart([char[]]@([char]92, [char]47))
            IsDirectory = $_.PSIsContainer
            Hash = if ($_.PSIsContainer) { '' } else { (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
        }
    } | Sort-Object -Property Relative)
}

function Test-ExactPayloadDirectory([string]$Path, [string]$Src) {
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.LinkType) { return $false }
    $left = @(Get-PayloadEntries $Src)
    $right = @(Get-PayloadEntries $Path)
    if ($left.Count -ne $right.Count) { return $false }
    for ($i = 0; $i -lt $left.Count; $i++) {
        if ($left[$i].Relative -ne $right[$i].Relative) { return $false }
        if ($left[$i].IsDirectory -ne $right[$i].IsDirectory) { return $false }
        if ($left[$i].Hash -ne $right[$i].Hash) { return $false }
    }
    return $true
}

function Remove-ExactPayloadDirectory([string]$Path, [string]$Src) {
    if (-not (Test-ExactPayloadDirectory $Path $Src)) { throw "not an exact payload copy: $Path" }
    Remove-Item -LiteralPath $Path -Recurse -Force
    Write-Output "removed exact legacy payload copy: $Path"
}

function Get-PythonCommand {
    # 返回 @(exe, 前缀参数数组);未找到返回 $null。与 install.sh 的 find_python 对齐。
    $code = 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)'
    foreach ($cmd in @('python3', 'python')) {
        if (Get-Command $cmd -ErrorAction SilentlyContinue) {
            & cmd.exe /c "$cmd -c `"$code`" >nul 2>nul"
            if ($LASTEXITCODE -eq 0) { return @($cmd, @()) }
        }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & cmd.exe /c "py -3 -c `"$code`" >nul 2>nul"
        if ($LASTEXITCODE -eq 0) { return @('py', @('-3')) }
    }
    return $null
}

function Invoke-Deploy([string]$Command) {
    # 仓库 hook 生命周期操作统一委托 deploy.py,与 install.sh 共用同一实现,
    # 保证核心安全语义跨平台一致（CR-0002 C2-D5）。
    if (-not (Test-Path -LiteralPath $Repo -PathType Container)) { throw "仓库路径不存在: $Repo" }
    & git -C $Repo rev-parse --is-inside-work-tree 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "不是 git 仓库: $Repo" }
    $py = Get-PythonCommand
    if (-not $py) { throw "未找到 Python >= 3.8；contract v2 hook 不能安全安装/操作" }
    $deployPy = Join-Path $project 'hooks\deploy.py'
    $allArgs = @()
    $allArgs += $py[1]
    $allArgs += $deployPy
    $allArgs += $Command
    $allArgs += $Repo
    $allArgs += '--source-root'
    $allArgs += $project
    if ($Force) { $allArgs += '--force' }
    if ($MigrateExisting) { $allArgs += '--migrate-existing' }
    & $py[0] $allArgs
    if ($LASTEXITCODE -ne 0) { throw "deploy $Command failed (exit $LASTEXITCODE)" }
}

$modeCount = [int]$Uninstall.IsPresent + [int]$Update.IsPresent + [int]$Status.IsPresent
if ($modeCount -gt 1) { throw "-Uninstall/-Update/-Status 不能同时使用" }
if ($MigrateExisting -and ($Uninstall -or $Update -or $Status)) { throw "-MigrateExisting 只能配合安装使用" }
if (-not $Repo -and ($Update -or $Status -or $MigrateExisting)) { throw "-Update/-Status/-MigrateExisting 需要 -Repo <path>" }

if ($Uninstall -and -not $Repo) {
    $skipped = 0
    foreach ($unit in $skillUnits) {
        $t = $unit.Target
        if (Test-Path -LiteralPath $t) {
            $item = Get-Item -LiteralPath $t -Force
            if ($item.LinkType -and (Test-LinkPointsToSkill $t $unit.Src)) {
                $item.Delete()
                Write-Output "removed link: $t"
            }
            elseif ($item.LinkType) {
                Write-InstallError "链接目标不是当前技能目录，未删除: $t"
                $skipped += 1
            }
            elseif (Test-ExactPayloadDirectory $t $unit.Src) {
                Remove-ExactPayloadDirectory $t $unit.Src
            }
            else {
                Write-InstallError "实际目录/文件无法证明归属，未删除: $t"
                $skipped += 1
            }
        }
    }
    if ($skipped -gt 0) { throw "uninstall incomplete: $skipped target(s) require manual review" }
    return
}

if ($Repo -and ($Uninstall -or $Update -or $Status)) {
    if ($Uninstall) { Invoke-Deploy 'uninstall' }
    elseif ($Update) { Invoke-Deploy 'update' }
    else { Invoke-Deploy 'status' }
    return
}

$skillConflicts = 0
foreach ($unit in $skillUnits) {
    $t = $unit.Target
    $parent = Split-Path -Parent $t
    if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
    if (Test-Path -LiteralPath $t) {
        $item = Get-Item -LiteralPath $t -Force
        if ($item.LinkType -and (Test-LinkPointsToSkill $t $unit.Src)) {
            $item.Delete()
        }
        elseif ($item.LinkType -and $Force) {
            Move-ToBackup $t
        }
        elseif ($item.LinkType) {
            Write-InstallError "已存在指向其他位置的链接，未删除: $t（可用 -Force 备份后重建）"
            $skillConflicts += 1
            continue
        }
        elseif (Test-ExactPayloadDirectory $t $unit.Src) {
            Remove-ExactPayloadDirectory $t $unit.Src
        }
        elseif ($Force) {
            Move-ToBackup $t
        }
        else {
            Write-InstallError "已存在非链接路径，未删除: $t（可用 -Force 备份后重建）"
            $skillConflicts += 1
            continue
        }
    }
    New-Item -ItemType Junction -Path $t -Target $unit.Src | Out-Null
    Write-Output "junction: $t -> $($unit.Src)"
}
if ($skillConflicts -gt 0) { throw "install incomplete: $skillConflicts skill target(s) require manual review or -Force" }

if ($Repo) {
    Invoke-Deploy 'install'
}
Write-Output 'done.'
