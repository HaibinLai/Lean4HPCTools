# Run bin\<exe>.exe once per line of a case list on a Windows GPU host (PowerShell counterpart of run_cases.sh).
#   powershell -ExecutionPolicy Bypass -File run_list.ps1 -exe <name> -list <cases.txt> -out <prefix> [-bin bin] [-path "<dll dirs>"]
# <prefix>.csv gets "exit,row" per case (MISSING when the probe printed no r<digit> row), <prefix>.err the stderr.
param([string]$exe, [string]$list, [string]$out, [string]$bin = "bin", [string]$path = "")
if ($path) { $env:PATH = "$path;" + $env:PATH }
$csv = "$out.csv"; $log = "$out.err"; Set-Content $csv 'exit,row'; Set-Content $log ''
foreach ($c in Get-Content $list) {
  $t = ($c -replace '#.*', '').Trim(); if (-not $t) { continue }
  $a = $t -split '\s+'
  $p = Start-Process -FilePath "$bin\$exe.exe" -ArgumentList $a -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$out.o" -RedirectStandardError "$out.e"
  $line = Get-Content "$out.o" | Where-Object { $_ -match '^r[0-9]' } | Select-Object -First 1
  Add-Content $log "== $t"; Get-Content "$out.e" | Add-Content $log
  if ($line) { Add-Content $csv "$($p.ExitCode),$line" } else { Add-Content $csv "$($p.ExitCode),MISSING,$t" }
}
Add-Content $csv 'LIST_DONE'
