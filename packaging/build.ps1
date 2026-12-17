$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$version = (Get-Content VERSION -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'VERSION inválida' }
python -m pip install -r requirements.txt pyinstaller pillow
if ($LASTEXITCODE -ne 0) { throw 'Dependências de build falharam' }
python packaging/make_icon.py
if ($LASTEXITCODE -ne 0) { throw 'Ícone não gerado' }
$source = 'unversioned'
if (Get-Command git -ErrorAction SilentlyContinue) {
    $rev = git rev-parse HEAD 2>$null
    if ($LASTEXITCODE -eq 0) { $source = $rev.Trim() }
}
if ($env:GITHUB_SHA -and $source -ne $env:GITHUB_SHA) { throw 'Fonte do build divergente' }
python release_manifest.py --write build/release.json --source $source
if ($LASTEXITCODE -ne 0) { throw 'Manifesto do build falhou' }
python -m PyInstaller --noconfirm --clean --windowed --onedir --name ArquitetoInfinity --icon build/infinity.ico --add-data "ui;ui" --add-data "VERSION;." --add-data "README.md;." --add-data "CHANGELOG.md;." --add-data "docs/arquitetura.md;docs" --add-data "docs/documento-mestre.md;docs" --add-data "docs/ARQUITETURA_REFERENCIA_INFINITY.md;docs" --add-data "build/release.json;." --add-data "packaging/infinity.ico;packaging" --hidden-import window_chrome --hidden-import role_scores --hidden-import resource_guard --hidden-import webview.platforms.edgechromium app.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller falhou' }
Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile build/MicrosoftEdgeWebview2Setup.exe
$sig = Get-AuthenticodeSignature build/MicrosoftEdgeWebview2Setup.exe
if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Microsoft Corporation') { throw 'Assinatura Microsoft WebView2 inválida' }
$iscc = Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Inno Setup 6\ISCC.exe'
if (!(Test-Path $iscc)) { throw 'Inno Setup 6 não localizado' }
& $iscc "/DAppVersion=$version" packaging/installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Compilação do instalador falhou' }
$setup = Get-Item build/installer/ArquitetoInfinity-Setup.exe
if ($setup.Length -ge 99MB) { throw 'Instalador excede limite seguro do GitHub' }
Get-FileHash $setup.FullName -Algorithm SHA256 | Format-List
