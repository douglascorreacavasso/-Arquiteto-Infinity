#ifndef AppVersion
  #error "AppVersion deve ser definida pelo build.ps1"
#endif
[Setup]
AppId={{C28BA1AE-7F96-44B9-BAD2-4E9917A93C74}
AppName=Arquiteto Infinity
AppVersion={#AppVersion}
AppPublisher=Douglas Corrêa Cavasso
AppPublisherURL=https://github.com/douglascorreacavasso/-Arquiteto-Infinity
AppUpdatesURL=https://github.com/douglascorreacavasso/-Arquiteto-Infinity
DefaultDirName={localappdata}\Programs\Arquiteto Infinity
DefaultGroupName=Arquiteto Infinity
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\build\installer
OutputBaseFilename=ArquitetoInfinity-Setup
SetupIconFile=..\build\infinity.ico
UninstallDisplayIcon={app}\ArquitetoInfinity.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
AppMutex=Local\ArquitetoInfinity.App
CloseApplications=no
RestartApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: checkedonce

[Files]
Source: "..\dist\ArquitetoInfinity\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\build\MicrosoftEdgeWebview2Setup.exe"; Flags: dontcopy

[Icons]
Name: "{userprograms}\Arquiteto Infinity"; Filename: "{app}\ArquitetoInfinity.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Arquiteto Infinity"; Filename: "{app}\ArquitetoInfinity.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\ArquitetoInfinity.exe"; Description: "Abrir Arquiteto Infinity"; Flags: nowait postinstall skipifsilent

[Code]
const
  RuntimeKey = 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function ValidRuntime(Root: Integer): Boolean;
var
  V: String;
begin
  Result := RegQueryStringValue(Root, RuntimeKey, 'pv', V) and (V <> '') and (V <> '0.0.0.0');
end;

function HasRuntime: Boolean;
begin
  Result := ValidRuntime(HKLM32) or ValidRuntime(HKCU32) or ValidRuntime(HKCU64);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if not HasRuntime then
  begin
    WizardForm.StatusLabel.Caption := 'Instalando Microsoft WebView2 Runtime...';
    ExtractTemporaryFile('MicrosoftEdgeWebview2Setup.exe');
    if not Exec(ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe'), '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, Code) then
      Result := 'Não foi possível iniciar a instalação do WebView2.'
    else if not HasRuntime then
      Result := 'WebView2 não disponível. Verifique a conexão com a internet e tente novamente. Código: ' + IntToStr(Code);
  end;
end;
