; ============================================================
;  点了么 · 安装程序（Inno Setup 6）
;  编译： installer\build.py  或  ISCC.exe installer\setup.iss
; ============================================================

#define AppName "点了么"
#define AppVersion "1.0.0"
#define AppExe "点了么.exe"
#define AppId "{{A7F3C1E2-5B4D-4E8A-9C61-2D7F0B93A5E4}"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=点了么
AppPublisherURL=https://github.com/Yahaha3/SoloClick
AppSupportURL=https://github.com/Yahaha3/SoloClick
AppUpdatesURL=https://github.com/Yahaha3/SoloClick
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
#ifdef PREVIEW
PrivilegesRequired=lowest
AppId={{PREVIEW-0000-0000-0000-000000000000}
OutputBaseFilename=preview-安装程序
#else
PrivilegesRequired=admin
AppId={#AppId}
OutputBaseFilename={#AppName}-{#AppVersion}-安装程序
#endif

ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
SetupIconFile=..\app\assets\dianleme.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
#ifdef CLASSIC
WizardStyle=classic
#else
WizardStyle=modern
#endif
DisableWelcomePage=no
WizardImageFile=assets\wizard.png
WizardSmallImageFile=assets\wizard-small.png
WizardImageStretch=yes
ShowLanguageDialog=no
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
UsePreviousTasks=no
VersionInfoVersion=1.0.0.0
VersionInfoDescription={#AppName} 安装程序
VersionInfoProductName={#AppName}
VersionInfoCompany=点了么
UsedUserAreasWarning=no

[Languages]
Name: "cn"; MessagesFile: "ChineseSimplified.isl"

[Messages]
SetupWindowTitle={#AppName} 安装程序
SetupAppTitle=安装程序
WelcomeLabel1=欢迎安装 [name]
WelcomeLabel2=这会把「{#AppName}」安装到你的电脑。%n%n安装程序会先检查系统环境，并在需要时一并安装拦截驱动，之后所有功能即可使用。
SelectTasksDesc=勾选需要的项目。不勾选也能正常使用，之后可以再运行安装程序补上。
SelectDirLabel3=安装程序会将「{#AppName}」安装到下面的文件夹。
SelectDirBrowseLabel=点击「下一步」继续；要选择其他文件夹，点击「浏览」。
InstallingLabel=正在安装「{#AppName}」，请稍候……
FinishedHeadingLabel=安装完成
FinishedLabelNoIcons=「{#AppName}」已安装到你的电脑。
FinishedLabel=「{#AppName}」已安装到你的电脑，可以从开始菜单或桌面快捷方式启动。
ClickFinish=点击「完成」结束安装。
RunEntryExec=运行 %1
RunEntryShellExec=查看 %1

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; Flags: unchecked
Name: "adminrun"; Description: "让程序始终以管理员身份运行（目标程序需要管理员权限时勾选）"; Flags: unchecked

[Files]
Source: "payload\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\interception.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\使用说明.txt"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "payload\license\*"; DestDir: "{app}\license"; Flags: ignoreversion
Source: "payload\driver\install-interception.exe"; DestDir: "{tmp}\drv"; Flags: deleteafterinstall

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\使用说明"; Filename: "{app}\使用说明.txt"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"; \
    ValueType: string; ValueName: "{app}\{#AppExe}"; ValueData: "~ RUNASADMIN"; \
    Tasks: adminrun; Flags: uninsdeletevalue

[Run]
Filename: "{tmp}\drv\install-interception.exe"; Parameters: "/install"; \
    StatusMsg: "正在安装 Interception 驱动……"; \
    Flags: runhidden waituntilterminated; Check: ShouldInstallDriver
Filename: "{app}\{#AppExe}"; Description: "立即运行 {#AppName}"; \
    Flags: nowait postinstall skipifsilent runasoriginaluser

[Code]
const
  { Inno 的颜色是 BGR：$00BBGGRR }
  ClrSig  = $00136AFF;   { #FF6A13 信号橙 }
  ClrInk  = $000E0E0E;
  ClrMute = $00909090;
  NeedMB  = 60;

var
  PrepPage: TWizardPage;
  BSys, KSys, VSys: TNewStaticText;
  BAdm, KAdm, VAdm: TNewStaticText;
  BDsk, KDsk, VDsk: TNewStaticText;
  BNet, KNet, VNet: TNewStaticText;
  BDrv, KDrv, VDrv: TNewStaticText;
  LblSep: TPanel;
  LblDrvTitle, LblDrvBody: TNewStaticText;
  ChkDriver: TNewCheckBox;
  DriverJustInstalled: Boolean;
  SysText: String;
  FreeMB: Cardinal;

function DriverReady(): Boolean;
begin
#ifdef FAKE_NODRV
  Result := False;
  Exit;
#endif
  { 驱动安装会注册 interception 服务，并落一份 .sys；两者取其一即可 }
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\interception')
         or FileExists(ExpandConstant('{sys}\drivers\interception.sys'))
         or FileExists(ExpandConstant('{sys}\interception.dll'));
end;

function WinDesc(): String;
var
  V: TWindowsVersion;
begin
  GetWindowsVersionEx(V);
  if (V.Major = 10) and (V.Build >= 22000) then
    Result := 'Windows 11'
  else if V.Major = 10 then
    Result := 'Windows 10'
  else
    Result := Format('Windows %d.%d', [V.Major, V.Minor]);
  Result := Result + '（64 位）';
end;

procedure AddText(Parent: TWinControl; Left, Top, Width, FontSize: Integer;
  const Caption: String; var Lbl: TNewStaticText);
begin
  Lbl := TNewStaticText.Create(PrepPage);
  Lbl.Parent := Parent;
  Lbl.Left := Left;
  Lbl.Top := Top;
  Lbl.Width := Width;
  Lbl.Height := 20;
  Lbl.AutoSize := False;
  Lbl.Caption := Caption;
  Lbl.Font.Size := FontSize;
  Lbl.Font.Color := ClrInk;
end;

procedure MakeRow(Parent: TWinControl; Top: Integer; const Key: String;
  var Bullet, KeyLbl, ValLbl: TNewStaticText);
begin
  AddText(Parent, 0, Top + 1, 18, 10, '', Bullet);
  AddText(Parent, 26, Top, 92, 10, Key, KeyLbl);
  AddText(Parent, 120, Top, Parent.Width - 120, 10, '', ValLbl);
end;

procedure SetRow(var Bullet, ValLbl: TNewStaticText; Ok: Boolean; const Value: String);
begin
  if Ok then
  begin
    Bullet.Caption := '■';
    Bullet.Font.Color := ClrSig;
  end
  else
  begin
    Bullet.Caption := '□';
    Bullet.Font.Color := ClrMute;
  end;
  ValLbl.Caption := Value;
end;

procedure RefreshPrep();
var
  Ready: Boolean;
begin
  Ready := DriverReady();

  SetRow(BSys, VSys, True, SysText);
  SetRow(BAdm, VAdm, True, '已获得（安装与驱动都要用到）');
  SetRow(BDsk, VDsk, FreeMB >= NeedMB,
    '可用 ' + IntToStr(FreeMB) + ' MB，需要约 ' + IntToStr(NeedMB) + ' MB');
  SetRow(BNet, VNet, True, '安装过程不需要联网');

  if Ready then
  begin
    SetRow(BDrv, VDrv, True, '已安装，硬件注入可用');
    ChkDriver.Visible := False;
    LblDrvTitle.Caption := '硬件注入已就绪';
    LblDrvBody.Caption :=
      '检测到 Interception 驱动。安装完成后，底部「注入」里的「硬件」这一档可以直接使用。';
  end
  else
  begin
    SetRow(BDrv, VDrv, False, '未检测到（可选，建议一并安装）');
    ChkDriver.Visible := True;
    ChkDriver.Checked := True;
    LblDrvTitle.Caption := '关于拦截驱动';
    LblDrvBody.Caption :=
      '驱动让按键直接进入驱动层。部分游戏会过滤掉系统模拟（SendInput）的按键，' +
      '装驱动后这类游戏也能收到。不装也能正常使用，只是走系统模拟。';
  end;
end;

procedure InitializeWizard();
var
  TotalMB: Cardinal;
begin
  SysText := WinDesc();
  FreeMB := 0;
  if not GetSpaceOnDisk(ExpandConstant('{sd}\'), True, FreeMB, TotalMB) then
    FreeMB := 9999;

  PrepPage := CreateCustomPage(wpWelcome, '安装前检查',
    '下面这些由安装程序自动完成，你不需要提前准备什么。');

  MakeRow(PrepPage.Surface, 0, '系统版本', BSys, KSys, VSys);
  MakeRow(PrepPage.Surface, 30, '管理员权限', BAdm, KAdm, VAdm);
  MakeRow(PrepPage.Surface, 60, '磁盘空间', BDsk, KDsk, VDsk);
  MakeRow(PrepPage.Surface, 90, '网络', BNet, KNet, VNet);
  MakeRow(PrepPage.Surface, 120, '拦截驱动', BDrv, KDrv, VDrv);

  LblSep := TPanel.Create(PrepPage);
  LblSep.Parent := PrepPage.Surface;
  LblSep.Left := 0;
  LblSep.Top := 162;
  LblSep.Width := PrepPage.SurfaceWidth;
  LblSep.Height := 1;
  LblSep.BevelOuter := bvNone;
  LblSep.Color := ClrMute;

  AddText(PrepPage.Surface, 0, 178, PrepPage.SurfaceWidth, 10, '', LblDrvTitle);
  LblDrvTitle.Font.Style := [fsBold];

  AddText(PrepPage.Surface, 0, 202, PrepPage.SurfaceWidth, 9, '', LblDrvBody);
  LblDrvBody.Height := 52;
  LblDrvBody.WordWrap := True;

  ChkDriver := TNewCheckBox.Create(PrepPage);
  ChkDriver.Parent := PrepPage.Surface;
  ChkDriver.Left := 0;
  ChkDriver.Top := 262;
  ChkDriver.Width := PrepPage.SurfaceWidth;
  ChkDriver.Height := 18;
  ChkDriver.Font.Size := 9;
  ChkDriver.Caption := '一并安装 Interception 驱动（安装后需要重启电脑）';

  RefreshPrep();
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = PrepPage.ID then
  begin
    if (not DriverReady()) and (not ChkDriver.Checked) then
      Result := MsgBox('没有勾选拦截驱动。' + #13#10 + #13#10 +
        '程序仍可正常使用，但按键走系统模拟，部分游戏会忽略这些按键。' + #13#10 +
        '确定继续吗？（之后想装可以再运行一次安装程序）',
        mbConfirmation, MB_YESNO) = IDYES;
  end;
end;

function ShouldInstallDriver(): Boolean;
begin
  Result := Assigned(ChkDriver) and (not WizardSilent) and ChkDriver.Checked
        and (not DriverReady());
  if Result then
    DriverJustInstalled := True;
end;

function NeedRestart(): Boolean;
begin
  Result := DriverJustInstalled;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if Assigned(PrepPage) and (CurPageID = PrepPage.ID) then
    RefreshPrep()
  else if CurPageID = wpFinished then
  begin
    if DriverJustInstalled then
      WizardForm.FinishedLabel.Caption :=
        '「点了么」已安装完成，拦截驱动也装好了。' + #13#10 + #13#10 +
        '驱动需要重启电脑才生效，重启后会走硬件注入。' + #13#10 +
        '也可以先点「完成」，之后再重启。'
    else
      WizardForm.FinishedLabel.Caption :=
        '「点了么」已安装完成，可以从开始菜单或桌面快捷方式启动。' + #13#10 + #13#10 +
        '按 F8 切换监听；每行右侧的方块开关可以单独停用某一项。' + #13#10 +
        '硬件注入需要在「注入」里选择「硬件」，或保持「自动」。';
  end;
end;
