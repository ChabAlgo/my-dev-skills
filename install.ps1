param(
    [ValidateSet("antigravity", "claude", "codex", "all", "workspace", "custom")]
    [string]$Target = "all",
    [string]$WorkspacePath = "",
    [ValidateSet("auto", "link", "copy")]
    [string]$Layout = "auto",
    [switch]$Verify, [switch]$Status, [switch]$Update, [switch]$Rollback, [switch]$DryRun, [string]$Backup
)
$ErrorActionPreference = "Stop"
$installerArgs = @((Join-Path $PSScriptRoot "install.py"), $Target.ToLowerInvariant())
if ($WorkspacePath) { $installerArgs += $WorkspacePath }
$installerArgs += @("--layout", $Layout.ToLowerInvariant())
if ($Verify) { $installerArgs += "--verify" }
if ($Status) { $installerArgs += "--status" }
if ($Update) { $installerArgs += "--update" }
if ($Rollback) { $installerArgs += "--rollback" }
if ($DryRun) { $installerArgs += "--dry-run" }
if ($Backup) { $installerArgs += @("--backup", $Backup) }
& py -3 -X utf8 -B @installerArgs
exit $LASTEXITCODE
