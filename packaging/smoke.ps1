$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$expected = Get-Content build/release.json -Raw | ConvertFrom-Json
$setup = (Resolve-Path build/installer/ArquitetoInfinity-Setup.exe).Path
$install = Join-Path $env:LOCALAPPDATA 'Programs\Arquiteto Infinity'
$data = Join-Path $env:LOCALAPPDATA 'ArquitetoInfinity'
$marker = Join-Path $data 'installer-smoke.txt'
$reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{C28BA1AE-7F96-44B9-BAD2-4E9917A93C74}_is1'
function Install-App {
    $p = Start-Process -FilePath $setup -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-' -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "Setup falhou: $($p.ExitCode)" }
    if (!(Test-Path (Join-Path $install 'ArquitetoInfinity.exe'))) { throw 'Aplicativo não instalado' }
    if (!(Test-Path $reg)) { throw 'Registro de instalação ausente' }
}
function Check-App([string]$credentialMode = '') {
    $result = Join-Path $data 'self-test.json'
    Remove-Item $result -ErrorAction SilentlyContinue
    $argsList = @('--self-test')
    if ($credentialMode) { $argsList += $credentialMode }
    $p = Start-Process -FilePath (Join-Path $install 'ArquitetoInfinity.exe') -ArgumentList $argsList -Wait -PassThru
    if ($p.ExitCode -ne 0 -or !(Test-Path $result)) { throw "Autoteste do EXE falhou: $($p.ExitCode)" }
    $state = Get-Content $result -Raw | ConvertFrom-Json
    if (!$state.ok) { throw 'Autoteste retornou falha' }
    if ($state.build.version -ne $expected.version -or $state.build.source -ne $expected.source -or $state.build.assets_verified -ne $expected.assets.PSObject.Properties.Count) { throw 'EXE divergente da fonte ou dos recursos empacotados' }
    if ((Get-ItemProperty $reg).DisplayVersion -ne $expected.version) { throw 'Versão do registro de instalação divergente' }
    Write-Host "EXE verificado: versão $($state.build.version), fonte $($state.build.source), recursos $($state.build.assets_verified)"
}
Install-App
Check-App '--installer-credential-write'
Set-Content $marker 'preservar'
$db = Join-Path $data 'infinity.sqlite3'
if (!(Test-Path $db)) { throw 'Banco local não criado' }
Install-App
if ((Get-Content $marker -Raw).Trim() -ne 'preservar' -or !(Test-Path $db)) { throw 'Reinstalação perdeu dados' }
Check-App '--installer-credential-read'
Remove-Item (Join-Path $data 'installer-credential-smoke.sqlite3') -ErrorAction Stop
$p = Start-Process -FilePath (Join-Path $install 'unins000.exe') -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw 'Desinstalação falhou' }
if ((Test-Path (Join-Path $install 'ArquitetoInfinity.exe')) -or !(Test-Path $db) -or !(Test-Path $marker)) { throw 'Desinstalação incorreta' }
Write-Host 'Instalação, autoteste do EXE, reinstalação e desinstalação passaram; dados, modelos e credenciais DPAPI de teste preservados.'
