# Run only on a clean Windows CI runner.
param([Parameter(Mandatory)][string]$File, [Parameter(Mandatory)][string]$Version)
$ErrorActionPreference = 'Stop'
function Run-Checked($path, $arg) {
  $proc = Start-Process -FilePath $path -ArgumentList $arg -PassThru -Wait
  if ($proc.ExitCode -ne 0) { throw "$path exited with $($proc.ExitCode)" }
}
$root = "$env:LOCALAPPDATA\Programs\DX5 Studio"
$data = "$env:LOCALAPPDATA\DX5 Studio"
if ((Test-Path $root) -or (Test-Path $data)) { throw "Expected a clean runner" }
New-Item -ItemType Directory -Path $data | Out-Null
Set-Content "$data\library.json" '[]'
Set-Content "$data\manual-preview" 'test'
Run-Checked $file '/S'
$exe = "$root\app\DX5 Studio.exe"
if ((Get-Content "$root\app\VERSION" -Raw).Trim() -ne $version) { throw "Wrong version" }
foreach ($folder in 'Programs','DesktopDirectory') {
  $link = Join-Path ([Environment]::GetFolderPath($folder)) 'DX5 Studio.lnk'
  if (!(Test-Path $link)) { throw "Missing shortcut $link" }
}
Run-Checked $exe '--self-test'
Run-Checked "$root\Uninstall.exe" '/S'
if (Test-Path $exe) { throw "Uninstall failed" }
if ((Get-Content "$data\library.json") -ne '[]' -or (Get-Content "$data\manual-preview") -ne 'test') {
  throw "User data changed"
}
Write-Host "$version installer, shortcuts, self-test and uninstall passed"
