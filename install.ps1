<#
.SYNOPSIS
  Install my-dev-skills into Antigravity, Claude Code, Codex, or a specific workspace.
.EXAMPLE
  .\install.ps1 -Target all
  .\install.ps1 -Target antigravity
  .\install.ps1 -Target workspace -WorkspacePath "C:\Temp\MyProject"
#>
param(
    [ValidateSet("antigravity", "claude", "codex", "all", "workspace")]
    [string]$Target = "all",
    [string]$WorkspacePath = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsSrc = Join-Path $RepoRoot "skills"
$ConfigSrc = Join-Path $RepoRoot "agents.config.json"

function Copy-SkillsTo {
    param([string]$DestRoot)
    New-Item -ItemType Directory -Force -Path $DestRoot | Out-Null
    $skillDirs = Get-ChildItem -LiteralPath $SkillsSrc -Directory
    foreach ($dir in $skillDirs) {
        $destSkill = Join-Path $DestRoot $dir.Name
        if (Test-Path $destSkill) {
            Remove-Item -LiteralPath $destSkill -Recurse -Force
        }
        Copy-Item -LiteralPath $dir.FullName -Destination $destSkill -Recurse -Force
        if ($dir.Name -eq "dev-council") {
            Copy-Item -LiteralPath $ConfigSrc -Destination (Join-Path $destSkill "agents.config.json") -Force
        }
    }
    Write-Host "[OK] Installed $($skillDirs.Count) skills to: $DestRoot" -ForegroundColor Green
}

switch ($Target) {
    "antigravity" {
        Copy-SkillsTo (Join-Path $HOME ".gemini\config\skills")
    }
    "claude" {
        Copy-SkillsTo (Join-Path $HOME ".claude\skills")
    }
    "codex" {
        Copy-SkillsTo (Join-Path $HOME ".agents\skills")
    }
    "all" {
        Copy-SkillsTo (Join-Path $HOME ".gemini\config\skills")
        Copy-SkillsTo (Join-Path $HOME ".claude\skills")
        Copy-SkillsTo (Join-Path $HOME ".agents\skills")
    }
    "workspace" {
        if (-not $WorkspacePath) {
            throw "WorkspacePath is required when -Target workspace is used."
        }
        Copy-SkillsTo (Join-Path $WorkspacePath ".agents\skills")
    }
}
