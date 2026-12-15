[Setup]
AppName=Hermes AI Agent
AppVersion=5.7
DefaultDirName={autopf}\Hermes AI Agent
DefaultGroupName=Hermes AI Agent
OutputDir=Output_Full
OutputBaseFilename=Hermes_v5.7_Setup
SetupIconFile=logo.ico
UninstallDisplayIcon={app}\logo.ico
Compression=lzma
SolidCompression=no
DiskSpanning=yes
DiskSliceSize=1900000000
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\Hermes_AI_Agent_v5.7.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "logo.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Users\spake\.ollama\models\*"; DestDir: "{%USERPROFILE}\.ollama\models"; Flags: ignoreversion recursesubdirs createallsubdirs nocompression

[Icons]
Name: "{group}\Hermes AI Agent"; Filename: "{app}\Hermes_AI_Agent_v5.7.exe"; IconFilename: "{app}\logo.ico"
Name: "{commondesktop}\Hermes AI Agent v5.7"; Filename: "{app}\Hermes_AI_Agent_v5.7.exe"; IconFilename: "{app}\logo.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\Hermes_AI_Agent_v5.7.exe"; Description: "{cm:LaunchProgram,Hermes AI Agent}"; Flags: nowait postinstall skipifsilent
