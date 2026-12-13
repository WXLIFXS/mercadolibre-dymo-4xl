#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#define AppExe "Guias-Termicas-4x6.exe"

[Setup]
AppId={{E4642F07-8A89-48C8-8442-82E1A28C83EC}
AppName=Guías Térmicas 4x6
AppVersion={#AppVersion}
AppPublisher=WXLIFXS
AppPublisherURL=https://github.com/WXLIFXS/mercadolibre-dymo-4xl
AppSupportURL=https://github.com/WXLIFXS/mercadolibre-dymo-4xl/issues
DefaultDirName={localappdata}\Programs\Guias Termicas 4x6
DefaultGroupName=Guías Térmicas 4x6
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\..\dist
OutputBaseFilename=Guias-Termicas-4x6-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
LicenseFile=..\..\LICENSE

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\Guias-Termicas-4x6-Portable.exe"; DestDir: "{app}"; DestName: "{#AppExe}"; Flags: ignoreversion
Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\Guías Térmicas 4x6"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{userdesktop}\Guías Térmicas 4x6"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,Guías Térmicas 4x6}"; Flags: nowait postinstall skipifsilent
