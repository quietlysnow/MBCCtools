# Close the selected LDPlayer instance and request a normal exit from the caller.
# Generated MFA queue entries call this with --window scoped.
# Keep this script in place while any instance uses it.
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][string]$Console,
    [Parameter(Mandatory)][ValidateRange(0, 2147483647)][int]$Index,
    [ValidateRange(0, 86400)][int]$Delay = 3
)
$ErrorActionPreference = 'Stop'
$exe = Get-Item -LiteralPath $Console
if ($exe.Name -ne 'ldconsole.exe' -or $exe.PSIsContainer) { throw 'Expected ldconsole.exe' }

# Never target all MFA processes. A shell proxy or an unknown parent fails closed.
$caller = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
$app = Get-Process -Id $caller
if ($app.ProcessName -ne 'MFAAvalonia' -or $app.StartTime -gt (Get-Process -Id $PID).StartTime) {
    throw 'Expected MFAAvalonia as the direct parent'
}
if ($PSCmdlet.ShouldProcess("LDPlayer $Index and MFA $caller", 'Close')) {
    & $exe.FullName quit --index $Index
    if ($LASTEXITCODE -ne 0) { throw "ldconsole failed: $LASTEXITCODE" }
    Start-Sleep -Seconds $Delay
    $app.Refresh()
    if (!$app.HasExited -and !$app.CloseMainWindow()) { throw 'MFA has no closable window' }
}
