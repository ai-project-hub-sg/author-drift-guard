# author-drift-guard 安装脚本
# 用法:
#   .\install.ps1                  # 仅挂载技能到各 agent 技能库（junction，免复制）
#   .\install.ps1 -Repo <path>     # 同时把 pre-push 钩子装入该仓库（硬链接优先，回退复制）
#   .\install.ps1 -Uninstall       # 移除各技能库中的挂载点（不动项目目录）
#   .\install.ps1 -Force           # 冲突路径移动到备份后重建（不删除原内容）
[CmdletBinding()]
param(
    [string]$Repo = '',
    [switch]$Uninstall,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$project   = Split-Path -Parent $MyInvocation.MyCommand.Path
$skillSrc  = Join-Path $project 'skill\author-drift-guard'
$skillName = 'author-drift-guard'
$targets   = @(
    "$env:USERPROFILE\.agents\skills\$skillName",
    "$env:APPDATA\devin\skills\$skillName",
    "$env:USERPROFILE\.codex\skills\$skillName",
    "$env:USERPROFILE\.claude\skills\$skillName"
)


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

function Test-LinkPointsToSkill([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    if (-not $item.LinkType) { return $false }
    $target = $item.Target
    if ($target -is [array]) { $target = $target[0] }
    if (-not $target) { return $false }
    try {
        return (ConvertTo-NormalizedPathText $target) -eq (ConvertTo-NormalizedPathText $skillSrc)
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

function Test-ExactPayloadDirectory([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Container)) { return $false }
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.LinkType) { return $false }
    $left = @(Get-PayloadEntries $skillSrc)
    $right = @(Get-PayloadEntries $Path)
    if ($left.Count -ne $right.Count) { return $false }
    for ($i = 0; $i -lt $left.Count; $i++) {
        if ($left[$i].Relative -ne $right[$i].Relative) { return $false }
        if ($left[$i].IsDirectory -ne $right[$i].IsDirectory) { return $false }
        if ($left[$i].Hash -ne $right[$i].Hash) { return $false }
    }
    return $true
}

function Remove-ExactPayloadDirectory([string]$Path) {
    if (-not (Test-ExactPayloadDirectory $Path)) { throw "not an exact payload copy: $Path" }
    Remove-Item -LiteralPath $Path -Recurse -Force
    Write-Output "removed exact legacy payload copy: $Path"
}

function Test-Python38 {
    $code = 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)'
    foreach ($cmd in @('python3', 'python')) {
        if (Get-Command $cmd -ErrorAction SilentlyContinue) {
            & cmd.exe /c "$cmd -c `"$code`" >nul 2>nul"
            if ($LASTEXITCODE -eq 0) { return $true }
        }
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & cmd.exe /c "py -3 -c `"$code`" >nul 2>nul"
        if ($LASTEXITCODE -eq 0) { return $true }
    }
    return $false
}

function Same-FileContent([string]$A, [string]$B) {
    if (-not (Test-Path -LiteralPath $A -PathType Leaf)) { return $false }
    if (-not (Test-Path -LiteralPath $B -PathType Leaf)) { return $false }
    return (Get-FileHash -LiteralPath $A -Algorithm SHA256).Hash -eq (Get-FileHash -LiteralPath $B -Algorithm SHA256).Hash
}

function Install-PayloadFile([string]$Source, [string]$Destination) {
    if (Test-Path -LiteralPath $Destination) {
        if (Same-FileContent $Source $Destination) {
            Write-Output "already current: $Destination"
            return
        }
        throw "refusing to replace unreviewed file: $Destination"
    }
    try {
        New-Item -ItemType HardLink -Path $Destination -Target $Source -ErrorAction Stop | Out-Null
        Write-Output "hardlink: $Destination"
    }
    catch {
        Copy-Item -LiteralPath $Source -Destination $Destination
        Write-Output "copy: $Destination"
    }
}

if ($Uninstall) {
    $skipped = 0
    foreach ($t in $targets) {
        if (Test-Path -LiteralPath $t) {
            $item = Get-Item -LiteralPath $t -Force
            if ($item.LinkType -and (Test-LinkPointsToSkill $t)) {
                $item.Delete()
                Write-Output "removed link: $t"
            }
            elseif ($item.LinkType) {
                Write-InstallError "链接目标不是当前技能目录，未删除: $t"
                $skipped += 1
            }
            elseif (Test-ExactPayloadDirectory $t) {
                Remove-ExactPayloadDirectory $t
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

$skillConflicts = 0
foreach ($t in $targets) {
    $parent = Split-Path -Parent $t
    if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
    if (Test-Path -LiteralPath $t) {
        $item = Get-Item -LiteralPath $t -Force
        if ($item.LinkType -and (Test-LinkPointsToSkill $t)) {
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
        elseif (Test-ExactPayloadDirectory $t) {
            Remove-ExactPayloadDirectory $t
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
    New-Item -ItemType Junction -Path $t -Target $skillSrc | Out-Null
    Write-Output "junction: $t -> $skillSrc"
}
if ($skillConflicts -gt 0) { throw "install incomplete: $skillConflicts skill target(s) require manual review or -Force" }

if ($Repo) {
    if (-not (Test-Path -LiteralPath $Repo -PathType Container)) { throw "仓库路径不存在: $Repo" }
    & git -C $Repo rev-parse --is-inside-work-tree 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "不是 git 仓库: $Repo" }
    if (-not (Test-Python38)) { throw "未找到 Python >= 3.8；contract v2 hook 不能安全安装" }

    $hooksRel = (& git -C $Repo rev-parse --git-path hooks 2>$null)
    if ($LASTEXITCODE -ne 0 -or -not $hooksRel) { throw "无法解析 git hooks 路径: $Repo" }
    if ([System.IO.Path]::IsPathRooted($hooksRel)) { $hooksDir = $hooksRel }
    else { $hooksDir = Join-Path $Repo $hooksRel }
    if (-not (Test-Path -LiteralPath $hooksDir)) { New-Item -ItemType Directory -Path $hooksDir -Force | Out-Null }

    $payload = @(
        @{ Name = 'pre-push'; Source = Join-Path $project 'hooks\pre-push' },
        @{ Name = 'author_drift_guard.py'; Source = Join-Path $project 'hooks\author_drift_guard.py' },
        @{ Name = 'mechanism.json'; Source = Join-Path $project 'mechanism.json' }
    )
    $conflicts = 0
    foreach ($entry in $payload) {
        $dst = Join-Path $hooksDir $entry.Name
        if ((Test-Path -LiteralPath $dst) -and (-not (Same-FileContent $entry.Source $dst)) -and (-not $Force)) {
            Write-InstallError "hooks 路径已有不同文件，未覆盖: $dst（可用 -Force 备份后重建）"
            $conflicts += 1
        }
    }
    if ($conflicts -gt 0) { throw "hook install refused: existing files require manual review or -Force" }

    foreach ($entry in $payload) {
        $dst = Join-Path $hooksDir $entry.Name
        if ((Test-Path -LiteralPath $dst) -and (-not (Same-FileContent $entry.Source $dst))) {
            Move-ToBackup $dst
        }
        Install-PayloadFile $entry.Source $dst
    }
    Write-Output "hook payload installed: $hooksDir"
}
Write-Output 'done.'
