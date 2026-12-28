$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$originalLocal = $env:LOCALAPPDATA
$install = Join-Path $originalLocal 'Programs\Arquiteto Infinity'
$old = (Resolve-Path 'ArquitetoInfinity-Setup.exe').Path
$new = (Resolve-Path 'build/installer/ArquitetoInfinity-Setup.exe').Path
if ((Get-FileHash $old -Algorithm SHA256).Hash -ne '64F05C350E225D565C148FA1E3D20B2CA3F613878219CE9DEF0950558818B603') { throw 'Previous installer identity mismatch' }
$expected = Get-Content build/release.json -Raw | ConvertFrom-Json
$out = New-Item -ItemType Directory -Path build/cain-proof -Force
$qa = Join-Path $env:RUNNER_TEMP 'infinity-cain-upgrade-profile'
New-Item -ItemType Directory -Path $qa -Force | Out-Null
function Install-Package($package) {
    $p = Start-Process -FilePath $package -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-' -Wait -PassThru
    if ($p.ExitCode -ne 0 -or !(Test-Path (Join-Path $install 'ArquitetoInfinity.exe'))) { throw 'Installer failure' }
}
function Run-App($profile, $arg, $version, $name) {
    $env:LOCALAPPDATA = $profile
    try {
        $data = Join-Path $profile 'ArquitetoInfinity'
        $report = Join-Path $data 'self-test.json'
        if (Test-Path $report) { Remove-Item -LiteralPath $report }
        $p = Start-Process -FilePath (Join-Path $install 'ArquitetoInfinity.exe') -ArgumentList '--self-test',$arg -PassThru -WindowStyle Hidden
        if (!$p.WaitForExit(90000)) { Stop-Process -Id $p.Id -ErrorAction SilentlyContinue; throw 'Synthetic upgrade app timeout' }
        if ($p.ExitCode -ne 0 -or !(Test-Path $report)) { throw 'App selftest failed' }
        $r = Get-Content $report -Raw | ConvertFrom-Json
        if (!$r.ok -or $r.build.version -ne $version) { throw 'Wrong app version' }
        Copy-Item $report (Join-Path $out.FullName $name)
        return $r
    } finally { $env:LOCALAPPDATA = $originalLocal }
}
Install-Package $old
$prior = Run-App $qa '--installer-credential-write' '0.30.1' 'prior-self-test.json'
$data = Join-Path $qa 'ArquitetoInfinity'
$marker = Join-Path $data 'cain-upgrade-marker.txt'
Set-Content $marker 'synthetic preserve'
$markerHash = (Get-FileHash $marker).Hash
$db = Join-Path $data 'infinity.sqlite3'
python scripts/qa_upgrade_db.py $db seed
if ($LASTEXITCODE -ne 0) { throw 'Old database fixture failed' }
Install-Package $new
$next = Run-App $qa '--installer-credential-read' $expected.version 'upgrade-self-test.json'
if ($next.build.source -ne $expected.source -or (Get-FileHash $marker).Hash -ne $markerHash) { throw 'Upgrade lost source identity or marker' }
python scripts/qa_upgrade_db.py $db verify
if ($LASTEXITCODE -ne 0) { throw 'Upgrade database did not preserve synthetic project' }
# Verify every installed frozen payload byte against the exact build directory.
$payloadRoot = (Resolve-Path 'dist/ArquitetoInfinity').Path
$files = @{}
Get-ChildItem -LiteralPath $payloadRoot -Recurse -File | ForEach-Object {
    $rel = [IO.Path]::GetRelativePath($payloadRoot,$_.FullName).Replace('\','/')
    $files[$rel] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $target = Join-Path $install $rel
    if (!(Test-Path $target) -or (Get-FileHash $target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $files[$rel]) { throw "Installed payload mismatch: $rel" }
}
$files | ConvertTo-Json | Set-Content (Join-Path $out.FullName 'payload-manifest.json')
$nativeQA = Join-Path $env:RUNNER_TEMP 'infinity-cain-native-installed'
New-Item -ItemType Directory -Path $nativeQA -Force | Out-Null
Set-Content (Join-Path $nativeQA '.infinity-cain-qa') 'synthetic'
$env:LOCALAPPDATA = $nativeQA
$env:INFINITY_CAIN_QA = '1'
try {
  $p = Start-Process -FilePath (Join-Path $install 'ArquitetoInfinity.exe') -ArgumentList '--native-cain-self-test' -PassThru -WindowStyle Hidden
  if (!$p.WaitForExit(150000)) { Stop-Process -Id $p.Id -ErrorAction SilentlyContinue; throw 'Installed native QA timeout in disposable CI' }
  $report = Join-Path $nativeQA 'ArquitetoInfinity/native-cain-self-test.json'
  if (Test-Path $report) { Copy-Item $report (Join-Path $out.FullName 'native-report.json') }
  if (Test-Path "$report.png") { Copy-Item "$report.png" (Join-Path $out.FullName 'native-window.png') }
  if ($p.ExitCode -ne 0 -or !(Test-Path $report)) { throw 'Installed native QA failed' }
  $r = Get-Content $report -Raw | ConvertFrom-Json
  if (!$r.ok -or !$r.creative -or !$r.closeRequested -or $r.providerCalls -ne 0 -or $r.dispatch) { throw 'Native QA invalid' }
} finally { $env:LOCALAPPDATA = $originalLocal; Remove-Item Env:INFINITY_CAIN_QA -ErrorAction SilentlyContinue }
$p = Start-Process -FilePath (Join-Path $install 'unins000.exe') -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru
if ($p.ExitCode -ne 0 -or (Test-Path (Join-Path $install 'ArquitetoInfinity.exe')) -or !(Test-Path $db) -or (Get-FileHash $marker).Hash -ne $markerHash) { throw 'Uninstall lost synthetic profile' }
@{version=$expected.version;source=$expected.source;priorVersion='0.30.1';upgrade=$true;cleanRepair=$true;uninstall=$true;credentialPreserved=$true;projectPreserved=$true;native=$true;payloadFiles=$files.Count;installerSha256=(Get-FileHash $new -Algorithm SHA256).Hash.ToLowerInvariant();installerSize=(Get-Item $new).Length} | ConvertTo-Json | Set-Content (Join-Path $out.FullName 'install-validation.json')
