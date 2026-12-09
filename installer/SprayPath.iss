; Inno Setup (https://jrsoftware.org/isinfo.php): iscc installer\SprayPath.iss  -> installer\Output\SprayPath-Setup.exe
; Requer dist\SprayPath.exe (python build_exe.py).
#define AppName "2D SprayPath"
#define AppVersion "15.0"

[Setup]
AppId={{6D2B6F5E-6B1A-4F0B-9B7B-2D5A5B0A1501}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\SprayPath
DefaultGroupName={#AppName}
OutputBaseFilename=SprayPath-Setup
OutputDir=Output
Compression=lzma2
SolidCompression=yes
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\SprayPath.exe
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Files]
Source: "..\dist\SprayPath.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\SprayPath.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\SprayPath.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\SprayPath.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
