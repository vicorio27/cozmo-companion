; Inno Setup script for a signed Cozmo Companion installer (future releases).
; Build:  ISCC.exe installer\CozmoCompanion.iss
; Sign:   signtool sign /fd SHA256 /a Output\CozmoCompanionSetup-*.exe
; (An unsigned build still shows a SmartScreen "More info > Run anyway"
;  prompt on first run; signing removes it.)
#define MyAppName "Cozmo Companion"
#define MyAppVersion "1.4.0"

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Cozmo Companion contributors
DefaultDirName={autopf}\CozmoCompanion
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=CozmoCompanionSetup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\*"; DestDir: "{app}"; Excludes: ".git\*,.venv\*,data\*,photos\*,recordings\*,models\*,__pycache__\*,*.pyc,installer\Output\*"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Cozmo Companion"; Filename: "{app}\CozmoCompanionSetup.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\CozmoCompanionSetup.exe"; Description: "Instalar y abrir Cozmo Companion"; Flags: nowait postinstall skipifsilent
