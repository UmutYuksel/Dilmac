; Dilmaç installer (Inno Setup 6). Built by `py pc\build_exe.py --setup`, which passes AppVersion, Project and
; (if present) VoiceModel. Per user, no admin rights: the program goes to %LOCALAPPDATA%\Programs\Dilmac, its data
; (settings, packs, logs) to %LOCALAPPDATA%\Dilmac (paths.py), so a reinstall or update keeps the settings.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef Project
  #define Project ".."
#endif

[Setup]
AppId={{6C1F3B9E-2D4A-4E8B-9F17-5A2C0D7E4B31}
AppName=Dilmaç
AppVersion={#AppVersion}
AppVerName=Dilmaç {#AppVersion}
AppPublisher=Dilmaç
AppComments=PS5 oyunlarının İngilizce altyazısını Türkçeye çevirip TV'de gösterir.
; Version info of the setup exe: code signing (SignPath, .signpath\) checks the product name and version of every file
; it signs; the same as in Dilmac.exe (build_exe.version_info_text).
VersionInfoVersion={#AppVersion}
VersionInfoTextVersion={#AppVersion}
VersionInfoProductName=Dilmaç
VersionInfoProductVersion={#AppVersion}
VersionInfoProductTextVersion={#AppVersion}
VersionInfoCompany=Dilmaç
VersionInfoDescription=Dilmaç kurulumu
VersionInfoCopyright=GNU AGPL-3.0
; What goes over the internet and how to turn it off, before anything is installed (SignPath's rule for software that
; sends data; README.md#privacy).
InfoBeforeFile={#Project}\installer\privacy.txt
DefaultDirName={localappdata}\Programs\Dilmac
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#Project}
OutputBaseFilename=Dilmac-Setup-{#AppVersion}
SetupIconFile={#Project}\pc\icon.ico
UninstallDisplayIcon={app}\Dilmac.exe
UninstallDisplayName=Dilmaç
LicenseFile={#Project}\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstüne kısayol koy"; GroupDescription: "Kısayollar:"

[Files]
Source: "{#Project}\Dilmac.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Project}\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
#ifdef VoiceModel
; Speaker recognition by voice (audio.py looks for it in the data folder). Kept on uninstall like the other data.
Source: "{#VoiceModel}"; DestDir: "{localappdata}\Dilmac\voices\model"; Flags: onlyifdoesntexist uninsneveruninstall
#endif

[Icons]
Name: "{autoprograms}\Dilmaç"; Filename: "{app}\Dilmac.exe"
Name: "{autodesktop}\Dilmaç"; Filename: "{app}\Dilmac.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Dilmac.exe"; Description: "Dilmaç'ı şimdi aç"; Flags: nowait postinstall skipifsilent
; The app's own updater (pc\updater.py) runs this setup silently with /relaunch=1: start the app again after it.
; Through Explorer, so the app starts with the desktop's environment: this setup inherited the old app's onefile
; variables (_PYI_*), with which the new exe would look for its Python DLL in the old app's deleted _MEI folder.
Filename: "{win}\explorer.exe"; Parameters: """{app}\Dilmac.exe"""; Flags: nowait; Check: Relaunch

[Code]
function Relaunch: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:relaunch|0}') = '1');
end;
