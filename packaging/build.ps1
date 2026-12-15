$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$version = (Get-Content VERSION -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'VERSION inválida' }
python -m pip install -r requirements.txt pyinstaller pillow
if ($LASTEXITCODE -ne 0) { throw 'Dependências de build falharam' }
python packaging/make_icon.py
if ($LASTEXITCODE -ne 0) { throw 'Ícone não gerado' }
python -m PyInstaller --noconfirm --clean --windowed --onedir --name ArquitetoInfinity --icon build/infinity.ico --add-data "programa/interface;ui" --hidden-import webview.platforms.edgechromium programa/nucleo/app.py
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
