param(
    [ValidateSet("antigravity", "claude", "codex", "all", "workspace")]
    [string]$Target = "all",
    [string]$WorkspacePath = "",
    [switch]$Verify
)
$ErrorActionPreference = "Stop"
$installerArgs = @((Join-Path $PSScriptRoot "install.py"), $Target.ToLowerInvariant())
if ($WorkspacePath) { $installerArgs += $WorkspacePath }
if ($Verify) { $installerArgs += "--verify" }
& py -3 -X utf8 -B @installerArgs
exit $LASTEXITCODE
