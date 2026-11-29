#ifndef MyAppVersion
#define MyAppVersion "2.2.1"
#endif

#ifndef ProjectRoot
#define ProjectRoot "."
#endif

#ifndef InstallerOutputDir
#define InstallerOutputDir "dist\installer"
#endif

[Setup]
AppId={{B7E7C620-4EB1-4E87-A172-29D2C86E8C82}
AppName=BudgetWise AI
AppVersion={#MyAppVersion}
AppPublisher=BudgetWise AI
DefaultDirName={localappdata}\Programs\BudgetWise AI
DefaultGroupName=BudgetWise AI
UninstallDisplayName=BudgetWise AI
UninstallDisplayIcon={app}\BudgetWise AI.exe
SetupIconFile={#ProjectRoot}\assets\BudgetWise_AI_logo.ico
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#InstallerOutputDir}
OutputBaseFilename=BudgetWiseAI-Setup-{#MyAppVersion}
SetupLogging=yes
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#ProjectRoot}\dist\BudgetWise AI.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\BudgetWise AI"; Filename: "{app}\BudgetWise AI.exe"; IconFilename: "{app}\BudgetWise AI.exe"
Name: "{autodesktop}\BudgetWise AI"; Filename: "{app}\BudgetWise AI.exe"; IconFilename: "{app}\BudgetWise AI.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BudgetWise AI.exe"; Description: "Launch BudgetWise AI"; Flags: postinstall nowait skipifsilent
