param(
    [ValidateSet("antigravity", "claude", "codex", "all", "workspace", "custom")]
    [string]$Target = "all",
    [string]$WorkspacePath = "",
    [ValidateSet("auto", "link", "copy")]
    [string]$Layout = "auto",
    [switch]$Verify
)
$ErrorActionPreference = "Stop"
$installerArgs = @((Join-Path $PSScriptRoot "install.py"), $Target.ToLowerInvariant())
if ($WorkspacePath) { $installerArgs += $WorkspacePath }
$installerArgs += @("--layout", $Layout.ToLowerInvariant())
if ($Verify) { $installerArgs += "--verify" }
& py -3 -X utf8 -B @installerArgs
exit $LASTEXITCODE
