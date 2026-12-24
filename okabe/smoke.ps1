# Starts an exe on the runner and checks where it writes. Ends only the process it started.
param([string]$Exe, [string]$Expect, [string]$Name, [string]$Shot)
$ErrorActionPreference = 'Stop'
$Exe = (Resolve-Path $Exe).Path
$dir = Split-Path $Exe
$places = $env:APPDATA, $env:LOCALAPPDATA, $env:TEMP, [Environment]::GetFolderPath('MyDocuments') | Where-Object { $_ -and (Test-Path $_) }
function Get-Hits { $places | ForEach-Object { Get-ChildItem $_ -Recurse -Force -ErrorAction SilentlyContinue } | Where-Object { $_.FullName -match $Name -and $_.FullName -notlike "$dir*" } | ForEach-Object FullName | Sort-Object -Unique }
$before = @(Get-Hits)
$p = Start-Process $Exe -WorkingDirectory $dir -PassThru
$tcp = @()
foreach ($i in 1..12) {
  Start-Sleep 2
  $tcp += @(Get-NetTCPConnection -OwningProcess $p.Id -ErrorAction SilentlyContinue | Where-Object RemoteAddress -notin '0.0.0.0', '::' | ForEach-Object { "$($_.RemoteAddress):$($_.RemotePort)" })
}
$p.Refresh()
if ($p.HasExited) { throw "$Name ended early with code $($p.ExitCode)" }
Write-Host "running, window title: '$($p.MainWindowTitle)'"
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bmp = New-Object System.Drawing.Bitmap $b.Width, $b.Height
[System.Drawing.Graphics]::FromImage($bmp).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size)
$bmp.Save($Shot)
$null = $p.CloseMainWindow()
if (-not $p.WaitForExit(8000)) { $p.Kill(); $p.WaitForExit() }
Write-Host "files beside the exe:"; Get-ChildItem (Join-Path $dir 'data') -Recurse -File | ForEach-Object { Write-Host "  $($_.FullName.Substring($dir.Length + 1)) $($_.Length)" }
if (-not (Test-Path (Join-Path $dir $Expect))) { throw "expected $Expect beside the exe" }
$new = @(Get-Hits | Where-Object { $_ -notin $before })
if ($new) { throw "wrote outside its folder:`n$($new -join "`n")" }
if ($tcp) { throw "network connections: $(($tcp | Sort-Object -Unique) -join ', ')" }
Write-Host "OK: starts, writes only beside the exe, no TCP connection seen (sampled every 2 s for 24 s)"
Remove-Item (Join-Path $dir 'data') -Recurse -Force
