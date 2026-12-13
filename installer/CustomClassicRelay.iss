; The relay's installer: build_relay.bat compiles it with Inno Setup 6 (ISCC /DAppVersion=x.y.z) into
; dist\CustomClassicRelay-setup.exe, from dist\CustomClassicRelay (relay_app.py, PyInstaller one folder).
;
; Named mscw.chat Relay since 2.1.17 (CustomClassic Relay before: an update keeps its folder and settings).
; Installed into a folder of its own (%LOCALAPPDATA%\Programs\mscw.chat Relay), for this Windows user
; only. Not one file to run from anywhere: run from a folder holding other programs' older Visual C++
; files (an unpacked game client in Downloads, say), Windows loads those instead of its own and the
; text recognition crashes. Its settings are in %APPDATA%\CustomClassic Relay.

#ifndef AppVersion
  #error Pass the version: ISCC /DAppVersion=2.1.13 installer\CustomClassicRelay.iss
#endif
#define AppName "mscw.chat Relay"
#define OldName "CustomClassic Relay"
#define AppExe "CustomClassicRelay.exe"
#define Source "..\dist\CustomClassicRelay"
#define Pictures "..\build\installer"

[Setup]
AppId={{3B8E2C51-7D94-4A1E-B6F0-5C2A9D7E4F13}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=mentulatv
AppPublisherURL=https://mscw.chat/guild
AppSupportURL=https://github.com/mentulatv/customclassic-chat/issues
AppCopyright=Not made or endorsed by Nexon
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} setup
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UsePreviousGroup=no
DisableDirPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.18362
InfoBeforeFile=disclaimer.txt
OutputDir=..\dist
OutputBaseFilename=CustomClassicRelay-setup
SetupIconFile=..\build\customclassic_chat.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardImageFile={#Pictures}\wizard.bmp
WizardSmallImageFile={#Pictures}\wizard_small.bmp
Compression=lzma2/ultra64
SolidCompression=yes
LZMANumBlockThreads=4
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; the program's folder is replaced whole on an update (nothing of the player's lives in it)
Type: filesandordirs; Name: "{app}\_internal"
; the shortcuts under its old name
Type: filesandordirs; Name: "{userprograms}\{#OldName}"
Type: files; Name: "{userdesktop}\{#OldName}.lnk"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im {#AppExe}"; Flags: runhidden; RunOnceId: "CloseRelay"
Filename: "{sys}\reg.exe"; Parameters: "delete HKCU\Software\Microsoft\Windows\CurrentVersion\Run /v ""{#OldName}"" /f"; Flags: runhidden; RunOnceId: "NoAutostart"

[Code]
// A running copy closes before its files are replaced.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if CheckForMutexes('CustomClassicRelay.single') then
  begin
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/f /im {#AppExe}', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(500);
  end;
end;

// Uninstalling removes the program; its settings (the guild code) go only if the player says so.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Settings: String;
begin
  if (CurUninstallStep = usPostUninstall) and not UninstallSilent then
  begin
    Settings := ExpandConstant('{userappdata}\{#OldName}');
    if DirExists(Settings) and
       (MsgBox('Also delete your settings (your guild code)?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then
      DelTree(Settings, True, True, True);
  end;
end;
