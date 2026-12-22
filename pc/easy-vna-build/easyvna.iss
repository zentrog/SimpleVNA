; Installationsprogramm fuer SimpleVNA PC (Inno Setup 6). GPL v3 oder neuer.
; Vorher bauen (bauen.py). Stage = Ordner mit Programm, Lizenzen und Herkunft.
#ifndef Stage
  #define Stage "dist\SimpleVNA"
#endif
#define Version "1.18"
#ifndef Kennung
  #define Kennung "6F1C3B52-9E0A-4F6B-9C1D-EA5E7A2B4D10"
#endif

[Setup]
AppId={{{#Kennung}}
AppName=SimpleVNA
AppVersion={#Version}
AppVerName=SimpleVNA {#Version}
AppPublisher=Andreas Bodyn, DO1ANB
AppPublisherURL=https://github.com/zentrog/SimpleVNA
AppSupportURL=https://github.com/zentrog/SimpleVNA/issues
AppUpdatesURL=https://github.com/zentrog/SimpleVNA/releases
AppCopyright=GPL v3 oder neuer
VersionInfoVersion={#Version}.0.0
VersionInfoCompany=Andreas Bodyn, DO1ANB
VersionInfoDescription=SimpleVNA Installationsprogramm
VersionInfoProductName=SimpleVNA
; Ordner: neu SimpleVNA; ein frueherer Ordner bleibt, ausser er heisst noch Easy-VNA (siehe [Code])
DefaultDirName={code:StandardOrdner}
UsePreviousAppDir=no
DefaultGroupName=SimpleVNA
UsePreviousGroup=no
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; alle Schritte zeigen, der Zielordner ist immer waehlbar
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=yes
DisableReadyPage=no
LicenseFile={#Stage}\lizenzen\GPL-3.0.txt
OutputDir=ausgabe
OutputBaseFilename=SimpleVNA-Setup-{#Version}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110
SetupIconFile=art\easyvna.ico
WizardImageFile=art\seite1.bmp,art\seite2.bmp
WizardSmallImageFile=art\klein1.bmp,art\klein2.bmp
CloseApplications=yes
ChangesAssociations=yes
UninstallDisplayIcon={app}\zeichen.ico
UninstallDisplayName=SimpleVNA

[Languages]
; Englisch zuerst: Windows-Sprache ohne Treffer (nicht deutsch) bekommt Englisch
Name: "en"; MessagesFile: "compiler:Default.isl"; InfoBeforeFile: "hinweise-en.txt"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"; InfoBeforeFile: "hinweise.txt"

[Messages]
de.WelcomeLabel1=Willkommen bei SimpleVNA
de.WelcomeLabel2=Dieser Assistent installiert SimpleVNA [name/ver] auf deinem Computer.%n%nAntennen, Kabel und Filter messen und verstehen.
en.WelcomeLabel1=Welcome to SimpleVNA
en.WelcomeLabel2=This wizard installs SimpleVNA [name/ver] on your computer.%n%nMeasure and understand antennas, cables and filters.

[CustomMessages]
de.StartApp=SimpleVNA PC starten
en.StartApp=Start SimpleVNA PC
de.Uninstall=SimpleVNA deinstallieren
en.Uninstall=Uninstall SimpleVNA

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; alte Programmbibliotheken entfernen, damit nach einem Update nichts Veraltetes liegen bleibt
Type: filesandordirs; Name: "{app}\_internal"
; Aufraeumen nach dem Umzug von Easy-VNA (bis 1.10) auf SimpleVNA: altes Programm und alte Verknuepfungen
Type: files; Name: "{app}\Easy-VNA.exe"
Type: files; Name: "{app}\Easy-VNA-LIZENZEN.md"
Type: filesandordirs; Name: "{autoprograms}\Easy-VNA"
Type: files; Name: "{autodesktop}\Easy-VNA PC.lnk"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\SimpleVNA PC"; Filename: "{app}\SimpleVNA.exe"; IconFilename: "{app}\zeichen.ico"
Name: "{group}\{cm:Uninstall}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SimpleVNA PC"; Filename: "{app}\SimpleVNA.exe"; IconFilename: "{app}\zeichen.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\SimpleVNA.exe"; Description: "{cm:StartApp}"; Flags: nowait postinstall skipifsilent
; Update aus dem Programm heraus: still installiert, danach wieder starten
Filename: "{app}\SimpleVNA.exe"; Flags: nowait; Check: NeuStarten

[Code]
function NeuStarten: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:NEUSTART|0}') = '1');
end;

var
  AltOrdner: String;

// Der Programmordner der bisherigen Installation ('' wenn es keine gibt)
function VorherigerOrdner: String;
var
  Schluessel, Wert: String;
begin
  Wert := '';
  Schluessel := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#Kennung}}_is1';
  if not RegQueryStringValue(HKCU, Schluessel, 'Inno Setup: App Path', Wert) then
    if not RegQueryStringValue(HKLM, Schluessel, 'Inno Setup: App Path', Wert) then
      Wert := '';
  Result := RemoveBackslashUnlessRoot(Wert);
end;

// Voreingestellter Ordner: eigener frueherer Ordner bleibt, der alte Standardname Easy-VNA wird SimpleVNA
function StandardOrdner(Param: String): String;
var
  Alt: String;
begin
  Alt := VorherigerOrdner;
  if (Alt = '') or (CompareText(ExtractFileName(Alt), 'Easy-VNA') = 0) then
    Result := ExpandConstant('{autopf}\SimpleVNA')
  else
    Result := Alt;
end;

function InitializeSetup: Boolean;
begin
  AltOrdner := VorherigerOrdner;
  Result := True;
end;

// Nach dem Umzug den alten Ordner Easy-VNA entfernen (nur dieser Name, Einstellungen liegen in %APPDATA%)
procedure CurStepChanged(CurStep: TSetupStep);
var
  SprachDatei: String;
begin
  // Wurde der Installer auf Englisch gefahren, startet auch das Programm englisch (die Flaggen im Programm aendern das jederzeit)
  if CurStep = ssPostInstall then
    if ActiveLanguage = 'en' then
    begin
      SprachDatei := ExpandConstant('{userappdata}\EasyVNA\sprache.txt');
      if not FileExists(SprachDatei) then
      begin
        ForceDirectories(ExtractFilePath(SprachDatei));
        SaveStringToFile(SprachDatei, 'en', False);
      end;
    end;
  if CurStep = ssPostInstall then
    if (AltOrdner <> '') and (CompareText(ExtractFileName(AltOrdner), 'Easy-VNA') = 0)
       and (CompareText(AltOrdner, ExpandConstant('{app}')) <> 0) then
      DelTree(AltOrdner, True, True, True);
end;

function SchonDa: Boolean;
var
  Schluessel: String;
begin
  Schluessel := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#Kennung}}_is1';
  Result := RegKeyExists(HKCU, Schluessel) or RegKeyExists(HKLM, Schluessel);
end;

// Beim Drueberinstallieren ist alles schon entschieden: Ordner und Verknuepfungen bleiben
function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := SchonDa and (PageID <> wpFinished);
end;
