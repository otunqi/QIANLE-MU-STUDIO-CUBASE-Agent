; MixAgent VST3 installer -- Inno Setup 6
; ASCII only (non-ASCII source breaks the compiler on some locales).

[Setup]
AppId={{7C4B2E18-9A3D-4F62-8B5E-1D9C3A7F2B64}
AppName=MixAgent
AppVersion=1.0.0
AppVerName=MixAgent 1.0.0
AppPublisher=QIANLE@MU STUDIO
AppCopyright=QIANLE@MU STUDIO
DefaultDirName={autopf}\MixAgent
DefaultGroupName=MixAgent
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=MixAgent-1.0.0-Setup
SetupIconFile=MixAgent.ico
UninstallDisplayIcon={app}\MixAgent.exe
UninstallDisplayName=MixAgent 1.0.0 (VST3)
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=yes
RestartApplications=no
VersionInfoVersion=1.0.0.0
VersionInfoCompany=QIANLE@MU STUDIO
VersionInfoDescription=MixAgent VST3 Setup
VersionInfoProductName=MixAgent
VersionInfoProductVersion=1.0.0

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut for MixAgent CLI"; GroupDescription: "Additional icons:"

[InstallDelete]
; remove a previously hand-copied build so no stale files survive
Type: filesandordirs; Name: "{commoncf}\VST3\MixAgent.vst3"

[Files]
Source: "payload\VST3\MixAgent.vst3\*"; DestDir: "{commoncf}\VST3\MixAgent.vst3"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "payload\MixAgent.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\daemon\*"; DestDir: "{app}\daemon"; Flags: ignoreversion
Source: "payload\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\MixAgent CLI"; Filename: "{app}\daemon\mixagent.cmd"; WorkingDir: "{app}\daemon"
Name: "{group}\README"; Filename: "{app}\README.md"
Name: "{group}\Uninstall MixAgent"; Filename: "{uninstallexe}"
Name: "{autodesktop}\MixAgent CLI"; Filename: "{app}\daemon\mixagent.cmd"; WorkingDir: "{app}\daemon"; Tasks: desktopicon

[UninstallDelete]
; the whole plug-in folder belongs to us
Type: filesandordirs; Name: "{commoncf}\VST3\MixAgent.vst3"

[Run]
Filename: "{app}\README.md"; Description: "Open the README"; Flags: postinstall shellexec nowait skipifsilent

[Code]
function PythonFound(): Boolean;
var
  P: String;
begin
  P := ExpandConstant('{localappdata}\Programs\Python\Python312\python.exe');
  if FileExists(P) then begin Result := True; exit; end;
  P := ExpandConstant('{localappdata}\Programs\Python\Python311\python.exe');
  if FileExists(P) then begin Result := True; exit; end;
  P := ExpandConstant('{localappdata}\Programs\Python\Python313\python.exe');
  Result := FileExists(P);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Msg: String;
begin
  if CurStep = ssPostInstall then
  begin
    if not PythonFound() then
    begin
      Msg := 'The plug-in is installed and works on its own (audio passes through, analysis runs in the plug-in).' + #13#10#13#10 +
             'Python 3.12 was not found in the usual location, so the local daemon (MixAgent CLI) may not start. ' +
             'Install Python 3 and run mixagent.cmd from the install folder if you want the agent side.';
      MsgBox(Msg, mbInformation, MB_OK);
    end;
    Msg := 'Restart Cubase (or rescan plug-ins) to see MixAgent under the Fx category.' + #13#10#13#10 +
           'Typical path: C:\Program Files\Common Files\VST3\MixAgent.vst3';
    MsgBox(Msg, mbInformation, MB_OK);
  end;
end;
