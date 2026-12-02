<#
.SYNOPSIS
    htipmp-worklog 一键安装脚本（Windows / PowerShell）

.DESCRIPTION
    把技能安装到 OpenCode 技能目录（默认 %USERPROFILE%\.config\opencode\skills），
    并检查 Python 与 requests 依赖。

    支持三种来源：
      1. 在仓库目录里直接运行（离线安装）
      2. 通过 git clone 下载仓库
      3. 通过 GitHub zip 包下载（无 git 时）

.EXAMPLE
    .\install.ps1

.EXAMPLE
    .\install.ps1 -Dest "D:\my-skills"

.EXAMPLE
    irm https://raw.githubusercontent.com/dxgegedev-max/htipmp-worklog/main/install.ps1 | iex
#>
[CmdletBinding()]
param(
    [string]$Repo = "dxgegedev-max/htipmp-worklog",
    [string]$Branch = "main",
    [string]$Dest = "",
    [switch]$SkipDependency
)

$ErrorActionPreference = "Stop"
$SkillName = "htipmp-worklog"
$DefaultRepo = "dxgegedev-max/htipmp-worklog"

# 用 irm | iex 安装时无法传参，可用环境变量指定仓库（Fork 场景）
if ($env:HTIPMP_REPO -and ($Repo -eq $DefaultRepo)) {
    $Repo = $env:HTIPMP_REPO
}

function Write-Step([string]$Message) {
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok([string]$Message) {
    Write-Host "OK  $Message" -ForegroundColor Green
}

function Write-Warn([string]$Message) {
    Write-Host "!!  $Message" -ForegroundColor Yellow
}

function Get-PythonCommand {
    foreach ($candidate in @("python", "python3", "py")) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) {
            if ($candidate -eq "py") {
                return @("py", "-3")
            }
            return @($candidate)
        }
    }
    return
}

# ---------- 1. 目标目录 ----------
if (-not $Dest) {
    if ($env:OPENCODE_SKILLS) {
        $Dest = $env:OPENCODE_SKILLS
    } elseif ($env:CLAUDE_SKILLS) {
        $Dest = $env:CLAUDE_SKILLS
    } else {
        $Dest = Join-Path $env:USERPROFILE ".config\opencode\skills"
    }
}
$Target = Join-Path $Dest $SkillName

# ---------- 2. 准备来源 ----------
$TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("htipmp-install-" + [Guid]::NewGuid().ToString("N"))
$SourceDir = $null
$LocalMode = $false

$ScriptDir = $PSScriptRoot
if (-not $ScriptDir -and $MyInvocation.MyCommand.Path) {
    $ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
}
if ($ScriptDir -and (Test-Path (Join-Path $ScriptDir "SKILL.md"))) {
    $SourceDir = $ScriptDir
    $LocalMode = $true
} else {
    New-Item -ItemType Directory -Force -Path $TempDir | Out-Null
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    $git = Get-Command git -ErrorAction SilentlyContinue
    $cloned = $false
    if ($git) {
        Write-Step "git clone https://github.com/$Repo.git ($Branch)"
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & git clone --depth 1 --branch $Branch "https://github.com/$Repo.git" (Join-Path $TempDir $SkillName) 2>&1 | Out-Null
        $cloneExit = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        if ($cloneExit -eq 0) {
            $SourceDir = Join-Path $TempDir $SkillName
            $cloned = $true
        } else {
            Write-Warn "git clone 失败，改用 zip 包下载"
        }
    }
    if (-not $cloned) {
        $zip = Join-Path $TempDir "repo.zip"
        $url = "https://github.com/$Repo/archive/refs/heads/$Branch.zip"
        Write-Step "下载 $url"
        Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $TempDir -Force
        $SourceDir = Join-Path $TempDir ("htipmp-worklog-" + $Branch)
        if (-not (Test-Path $SourceDir)) {
            $found = Get-ChildItem $TempDir -Directory | Where-Object { $_.Name -like "htipmp-worklog-*" } | Select-Object -First 1
            if (-not $found) { throw "下载完成但找不到解压后的仓库目录。" }
            $SourceDir = $found.FullName
        }
    }
}

# ---------- 3. 安装文件 ----------
Write-Step "安装到 $Target"
if (Test-Path $Target) {
    Write-Warn "目标目录已存在，将覆盖 SKILL.md、scripts、references（用户配置不受影响）"
}
New-Item -ItemType Directory -Force -Path $Target | Out-Null
Copy-Item (Join-Path $SourceDir "SKILL.md") $Target -Force
foreach ($folder in @("scripts", "references")) {
    $from = Join-Path $SourceDir $folder
    if (Test-Path $from) {
        $to = Join-Path $Target $folder
        if (Test-Path $to) { Remove-Item $to -Recurse -Force }
        Copy-Item $from $to -Recurse -Force
    }
}
Get-ChildItem $Target -Recurse -Include "__pycache__", "*.pyc" -Force -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Write-Ok "技能文件已安装"

# ---------- 4. 依赖检查 ----------
$python = @(Get-PythonCommand)
if ($python.Count -eq 0) {
    Write-Warn "没有找到 Python，请先安装 Python 3.9+（https://www.python.org/downloads/）"
} else {
    $pythonExe = $python[0]
    $pythonArgs = if ($python.Count -gt 1) { $python[1..($python.Count - 1)] } else { @() }

    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    & $pythonExe @pythonArgs -c "import requests" 2>$null
    $hasRequests = ($LASTEXITCODE -eq 0)
    if (-not $hasRequests) {
        if ($SkipDependency) {
            Write-Warn "缺少 requests，已跳过自动安装（-SkipDependency）。请手动执行: python -m pip install requests"
        } else {
            Write-Step "安装依赖 requests"
            & $pythonExe @pythonArgs -m pip install --user requests
            if ($LASTEXITCODE -ne 0) {
                Write-Warn "自动安装失败，请手动执行: python -m pip install requests"
            }
        }
    } else {
        Write-Ok "requests 已安装"
    }
    $ErrorActionPreference = $prevEap

    $script = Join-Path $Target "scripts\htipmp.py"
    if (Test-Path $script) {
        Write-Step "验证安装"
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & $pythonExe @pythonArgs $script --version
        $ErrorActionPreference = $prevEap
    }
}

# ---------- 5. 清理 ----------
if ((Test-Path $TempDir) -and (-not $LocalMode)) {
    Remove-Item $TempDir -Recurse -Force -ErrorAction SilentlyContinue
}

# ---------- 6. 后续步骤 ----------
Write-Host ""
Write-Host "安装完成，下一步：" -ForegroundColor Green
Write-Host "  1) 打开 OpenCode，说一句：帮我写今天的日志"
Write-Host "  2) 首次会要求配置账号："
Write-Host "     python `"$Target\scripts\htipmp.py`" setup --username <用户名>"
Write-Host "  3) 检查登录状态："
Write-Host "     python `"$Target\scripts\htipmp.py`" doctor"
Write-Host ""
Write-Host "卸载：删除目录 $Target 即可（账号配置在 ~\.config\opencode\htipmp.json，可单独删除）。"
