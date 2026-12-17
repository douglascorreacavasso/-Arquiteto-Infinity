# Gera um instalador Windows a partir do que está NESTA pasta do projeto, agora.
# Chamado por GERAR_INSTALADOR.bat. Nada é baixado do GitHub: o instalador sempre
# reflete o código e a versão que estão no disco no momento do clique.
param([switch]$SemAbrirPasta)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$Ferramentas = $PSScriptRoot
$Projeto = (Resolve-Path (Join-Path $Ferramentas '..')).Path
$Saida = Join-Path $Projeto 'instalador_gerado'
$Build = Join-Path $Projeto '_build_instalador'
New-Item -ItemType Directory -Force -Path $Saida, $Build | Out-Null
$Carimbo = Get-Date -Format 'yyyyMMdd_HHmmss'
$Log = Join-Path $Saida "log_$Carimbo.txt"
Start-Transcript -Path $Log -Force | Out-Null

function Etapa([string]$Texto) { Write-Host ''; Write-Host "==> $Texto" -ForegroundColor Cyan }
function Falha([string]$Texto) { Write-Host ''; Write-Host "ERRO: $Texto" -ForegroundColor Red; Write-Host "Log completo: $Log"; Stop-Transcript | Out-Null; exit 1 }
function Conferir([string]$Etapa) { if ($LASTEXITCODE -ne 0) { Falha "$Etapa falhou (código $LASTEXITCODE)." } }

try {
    Etapa "Projeto: $Projeto"

    # 1) Python (prefere 3.12/3.13, que têm mais pacotes prontos para Windows)
    Etapa 'Procurando Python'
    $Python = $null
    foreach ($v in @('-3.12', '-3.13', '-3.11', '-3')) {
        try { $exe = & py $v -c 'import sys;print(sys.executable)' 2>$null; if ($LASTEXITCODE -eq 0 -and $exe) { $Python = $exe.Trim(); break } } catch { }
    }
    if (-not $Python) { $cmd = Get-Command python -ErrorAction SilentlyContinue; if ($cmd) { $Python = $cmd.Source } }
    if (-not $Python) { Falha 'Python 3 não encontrado. Instale em https://www.python.org/downloads/ (marque "Add to PATH") e rode de novo.' }
    Write-Host "Python: $Python"

    # 2) instalador.json (criado automaticamente na primeira vez)
    $Config = Join-Path $Projeto 'instalador.json'
    if (-not (Test-Path $Config)) {
        Etapa 'Primeira vez neste projeto: detectando como ele roda'
        & $Python (Join-Path $Ferramentas 'detectar.py') $Projeto
        if ($LASTEXITCODE -eq 3) { Falha 'Não consegui detectar o tipo do projeto. Veja ferramentas_instalador\LEIA-ME.md.' }
        Conferir 'Detecção'
    }
    Etapa 'Lendo instalador.json'
    $CfgCompleta = Join-Path $Build 'config.json'
    & $Python (Join-Path $Ferramentas 'configuracao.py') $Config --salvar $CfgCompleta
    Conferir 'Validação do instalador.json'
    $Cfg = Get-Content $CfgCompleta -Raw -Encoding UTF8 | ConvertFrom-Json
    Write-Host ("{0} · versão {1} · modo {2}" -f $Cfg.nome, $Cfg.versao, $Cfg.modo) -ForegroundColor Green

    # 3) Inno Setup (compilador do instalador)
    Etapa 'Procurando Inno Setup 6'
    $Iscc = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $Iscc) {
        $r = Read-Host 'Inno Setup 6 não está instalado. Instalar agora pelo winget? (S/N)'
        if ($r -notmatch '^[sS]') { Falha 'Inno Setup é necessário. Baixe em https://jrsoftware.org/isdl.php' }
        winget install -e --id JRSoftware.InnoSetup --accept-source-agreements --accept-package-agreements
        $Iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
        if (-not $Iscc) { Falha 'Inno Setup não encontrado após a instalação. Feche e abra este .bat de novo.' }
    }
    Write-Host "Inno Setup: $Iscc"

    # 4) Ambiente isolado de build (não mexe no Python do sistema)
    Etapa 'Preparando ambiente de build isolado'
    $Venv = Join-Path $Build 'venv'
    $VenvPy = Join-Path $Venv 'Scripts\python.exe'
    if (-not (Test-Path $VenvPy)) { & $Python -m venv $Venv; Conferir 'Criação do ambiente' }
    & $VenvPy -m pip install --disable-pip-version-check -q --upgrade pip
    Conferir 'Atualização do pip'
    $env:PATH = (Join-Path $Venv 'Scripts') + ';' + $env:PATH

    # 5) Montar o programa
    Etapa 'Montando o programa (pode demorar alguns minutos na primeira vez)'
    $Pacote = Join-Path $Build 'pacote'
    if (Test-Path $Pacote) { Remove-Item $Pacote -Recurse -Force }
    & $VenvPy (Join-Path $Ferramentas 'construir.py') --projeto $Projeto --saida $Pacote | Tee-Object -Variable saidaConstruir
    Conferir 'Montagem do programa'
    $Payload = ($saidaConstruir | Where-Object { $_ -like 'PAYLOAD=*' } | Select-Object -Last 1) -replace '^PAYLOAD=', ''
    if (-not $Payload) { Falha 'Montagem não informou a pasta do programa.' }

    # 6) Gerar o instalador
    Etapa 'Gerando o instalador'
    $NomeSaida = "{0}-Setup-{1}" -f $Cfg.pasta, $Cfg.versao
    $IssProprio = ''
    if ($Cfg.modo -eq 'pronto' -and $Cfg.pronto.iss) { $IssProprio = Join-Path $Projeto $Cfg.pronto.iss }
    if ($IssProprio) {
        & $Iscc "/DPackageVersion=$($Cfg.versao)" "/DOutputFile=$NomeSaida" "/O$Saida" $IssProprio
        Conferir 'Inno Setup'
    } else {
        $Repo = 'local/' + $Cfg.pasta
        try {
            $url = (& git -C $Projeto remote get-url origin 2>$null)
            if ($url -match 'github\.com[:/]([^/]+)/([^/]+?)(\.git)?$') { $Repo = "$($Matches[1])/$($Matches[2])" }
        } catch { }
        $Iss = Join-Path $Build 'instalador.iss'
        & $VenvPy (Join-Path $Ferramentas 'gerar_iss.py') --projeto $Projeto --payload $Payload --repo $Repo --saida $Saida --iss $Iss
        Conferir 'Geração do script do instalador'
        & $Iscc "/F$NomeSaida" $Iss
        Conferir 'Inno Setup'
    }
    $Exe = Join-Path $Saida "$NomeSaida.exe"
    if (-not (Test-Path $Exe)) { Falha "Instalador não encontrado em $Exe" }
    $Hash = (Get-FileHash $Exe -Algorithm SHA256).Hash
    Set-Content -Path (Join-Path $Saida "$NomeSaida.sha256.txt") -Value "$Hash  $NomeSaida.exe" -Encoding ASCII

    Etapa 'PRONTO'
    Write-Host "Instalador: $Exe" -ForegroundColor Green
    Write-Host "Versão: $($Cfg.versao)  ·  SHA256: $Hash"
    Write-Host 'Execute o instalador gerado. Seus dados do programa (pasta do usuário) não são apagados.'
    Stop-Transcript | Out-Null
    if (-not $SemAbrirPasta) { Start-Process explorer.exe "/select,`"$Exe`"" }
    exit 0
} catch {
    Falha $_.Exception.Message
}
