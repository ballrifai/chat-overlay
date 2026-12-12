[Setup]
AppId=ChatOverlay
AppName=ChatOverlay
AppVersion=1.0.1
AppPublisher=ChatOverlay contributors
DefaultDirName={localappdata}\Programs\ChatOverlay
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
UninstallDisplayIcon={app}\ChatOverlay.exe
OutputDir=..\release\onboarding
OutputBaseFilename=ChatOverlay-v1.0.1-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
#ifdef SignBuild
SignTool=ChatOverlaySign
SignedUninstaller=yes
#endif

[Files]
Source: "..\dist\ChatOverlay\ChatOverlay.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\ChatOverlay\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"
Source: "..\THIRD-PARTY-NOTICES.md"; DestDir: "{app}"
Source: "..\build\installer-licenses\*"; DestDir: "{app}\licenses"; Flags: recursesubdirs

[Icons]
Name: "{userprograms}\ChatOverlay"; Filename: "{app}\ChatOverlay.exe"

[Run]
Filename: "{app}\ChatOverlay.exe"; Description: "Open ChatOverlay"; Flags: nowait postinstall skipifsilent
