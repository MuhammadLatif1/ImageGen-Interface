; Inno Setup 6. Build with: iscc /DAppVersion=0.1.0 packaging\installer.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7C0B8C0E-5B0B-4C57-9D53-6E1B8F0A2D41}
AppName=Local ImageGen
AppVersion={#AppVersion}
AppVerName=Local ImageGen {#AppVersion}
DefaultDirName={localappdata}\Programs\LocalImageGen
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=LocalImageGen
CloseApplications=yes
OutputDir=..\dist
OutputBaseFilename=LocalImageGen-Setup
SetupIconFile=..\build\icon.ico
UninstallDisplayIcon={app}\LocalImageGen.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Messages]
SetupAppTitle=O'rnatish
SetupWindowTitle=%1 - o'rnatish
UninstallAppTitle=O'chirish
UninstallAppFullTitle=%1 - o'chirish
WelcomeLabel1=[name] o'rnatuvchisiga xush kelibsiz
WelcomeLabel2=Kompyuteringizga [name/ver] o'rnatiladi.%n%nAI modellar va ComfyUI o'rnatuvchiga kirmaydi, ularni alohida o'rnatasiz.
WizardSelectDir=O'rnatish joyi
SelectDirDesc=[name] qayerga o'rnatilsin?
SelectDirLabel3=[name] quyidagi papkaga o'rnatiladi.
SelectDirBrowseLabel=Davom etish uchun "Keyingi"ni bosing. Boshqa papka kerak bo'lsa, "Tanlash"ni bosing.
WizardSelectTasks=Qo'shimcha amallar
SelectTasksDesc=Yana nimalar bajarilsin?
SelectTasksLabel2=Kerakli amallarni belgilab, "Keyingi"ni bosing.
WizardReady=O'rnatishga tayyor
ReadyLabel1=[name] o'rnatishga tayyor.
ReadyLabel2a=Boshlash uchun "O'rnatish"ni bosing.
ReadyLabel2b=Boshlash uchun "O'rnatish"ni bosing.
ReadyMemoDir=O'rnatish joyi:
ReadyMemoTasks=Qo'shimcha amallar:
WizardPreparing=Tayyorlanmoqda
PreparingDesc=[name] o'rnatishga tayyorlanmoqda.
WizardInstalling=O'rnatilmoqda
InstallingLabel=Kutib turing, [name] o'rnatilmoqda.
FinishedHeadingLabel=[name] o'rnatildi
FinishedLabel=[name] o'rnatildi. Uni Start menyusidan ochishingiz mumkin.
FinishedLabelNoIcons=[name] o'rnatildi.
ClickFinish=Yopish uchun "Tugatish"ni bosing.
RunEntryExec=%1 ni ishga tushirish
ButtonBack=< &Orqaga
ButtonNext=&Keyingi >
ButtonInstall=O'&rnatish
ButtonCancel=Bekor qilish
ButtonFinish=&Tugatish
ButtonBrowse=T&anlash...
ButtonWizardBrowse=T&anlash...
ButtonYes=&Ha
ButtonNo=&Yo'q
ExitSetupTitle=O'rnatishni to'xtatish
ExitSetupMessage=O'rnatish tugamadi. Hozir chiqsangiz, dastur o'rnatilmaydi.%n%nChiqilsinmi?
SetupAppRunningError=%1 hozir ishlab turibdi.%n%nUni yoping va "OK"ni bosing yoki "Cancel" bilan chiqing.
UninstallAppRunningError=%1 hozir ishlab turibdi.%n%nUni yoping va "OK"ni bosing yoki "Cancel" bilan chiqing.
ConfirmUninstall=%1 o'chirilsinmi? Yaratilgan rasmlar va sozlamalar saqlanib qoladi.
UninstalledAll=%1 kompyuterdan o'chirildi.
StatusExtractFiles=Fayllar nusxalanmoqda...
StatusCreateIcons=Yorliqlar yaratilmoqda...
StatusUninstalling=%1 o'chirilmoqda...

[Tasks]
Name: "desktopicon"; Description: "Ish stoliga yorliq qo'yish"; Flags: unchecked

[InstallDelete]
; an update must not mix old and new library files
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\LocalImageGen\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Local ImageGen"; Filename: "{app}\LocalImageGen.exe"
Name: "{autodesktop}\Local ImageGen"; Filename: "{app}\LocalImageGen.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\LocalImageGen.exe"; Description: "Local ImageGen"; Flags: nowait postinstall skipifsilent
