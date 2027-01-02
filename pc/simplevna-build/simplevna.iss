; Installationsprogramm fuer SimpleVNA PC (Inno Setup 6). GPL v3 oder neuer.
; Vorher bauen (bauen.py). Stage = Ordner mit Programm, Lizenzen und Herkunft.
#ifndef Stage
  #define Stage "dist\SimpleVNA"
#endif
#define Version "1.21"
; Zweite Nutzlast fuer Windows 7 und 8 ("Classic": Python 3.8, Qt 5.15), gebaut mit paket_win7.py. Fehlt der Ordner,
; entsteht ein Installer nur fuer Windows 10 und 11, der Windows 7/8 mit einer Meldung abweist.
#ifndef StageWin7
  #define StageWin7 "stage-win7"
#endif
#if FileExists(StageWin7 + "\SimpleVNA.exe")
  #define HatWin7
#endif
; Windows-7-USB-Treiber (siehe treiber-win7\LIESMICH.txt): vorher treiber_bauen.py ausfuehren
#if FileExists("treiber-win7\ausgabe\simplevna-cdc.cat")
  #define HatTreiber
#endif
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
; immer fuer alle Benutzer, keine Frage nach dem Installationsmodus (Treiber und Zertifikat brauchen Administratorrechte)
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; alle Schritte zeigen, der Zielordner ist immer waehlbar
DisableWelcomePage=no
DisableDirPage=no
DirExistsWarning=no
DisableProgramGroupPage=yes
DisableReadyPage=no
LicenseFile={#Stage}\lizenzen\GPL-3.0.txt
OutputDir=ausgabe
OutputBaseFilename=SimpleVNA-Setup-{#Version}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
WizardSizePercent=110
SetupIconFile=art\simplevna.ico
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
de.RueckTitel=Anonyme Rückmeldung
en.RueckTitel=Anonymous feedback
de.RueckUnter=Hilf mit, SimpleVNA besser zu machen
en.RueckUnter=Help make SimpleVNA better
de.RueckText=SimpleVNA kann anonym melden, welches Messgerät benutzt wird und ob Verbinden, Kalibrieren und Firmware-Aufspielen geklappt haben (Gerätemodell, Firmware, Ergebnisse, Programmversion, Betriebssystem). Es werden keine Namen, keine Seriennummer, keine Rufzeichen und keine Messkurven gesendet. Dein Klick auf "Weiter" bestätigt deine Auswahl. Du kannst das jederzeit im Programm unter "Über SimpleVNA" ändern. Mehr steht im Datenschutz (docs/DATENSCHUTZ.md).
en.RueckText=SimpleVNA can report anonymously which instrument is used and whether connecting, calibrating and flashing worked (device model, firmware, results, program version, operating system). No names, serial numbers, call signs or measurement curves are sent. Clicking "Next" confirms your choice. You can change it at any time in the program under "About SimpleVNA". More in the privacy notice (docs/DATENSCHUTZ.md).
de.RueckHaken=Anonyme Geräte- und Programmdaten senden (empfohlen)
en.RueckHaken=Send anonymous device and program data (recommended)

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
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: NeuesWindows
#ifdef HatWin7
Source: "{#StageWin7}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: AltesWindows
#endif
; Anschluss-Helfer: macht einen haengenden USB-Anschluss ohne Windows-Rueckfrage frei (geplante Aufgabe, nur mit Administratorrechten eingerichtet)
Source: "anschluss-helfer\*.ps1"; DestDir: "{app}\anschluss-helfer"; Flags: ignoreversion
#ifdef HatTreiber
Source: "treiber-win7\ausgabe\simplevna-cdc.inf"; DestDir: "{app}\treiber"; Flags: ignoreversion; Check: AltesWindows
Source: "treiber-win7\ausgabe\simplevna-cdc.cat"; DestDir: "{app}\treiber"; Flags: ignoreversion; Check: AltesWindows
Source: "treiber-win7\ausgabe\simplevna-dfu.inf"; DestDir: "{app}\treiber"; Flags: ignoreversion; Check: AltesWindows
Source: "treiber-win7\ausgabe\simplevna-dfu.cat"; DestDir: "{app}\treiber"; Flags: ignoreversion; Check: AltesWindows
; Update-Modus-Treiber des LiteVNA 64 (USB 2E3C:DF11): auf JEDEM Windows mitgeliefert. Das Programm richtet ihn selbst ein (usbtreiber.py),
; sobald ein Geraet im Update-Modus ohne Treiber gefunden wird. Das Zertifikat wird erst dann und nur mit der Windows-Rueckfrage eingetragen.
Source: "treiber-win7\ausgabe\SimpleVNA-Treiber.cer"; DestDir: "{app}\treiber"; Flags: ignoreversion
Source: "treiber-win7\ausgabe\simplevna-dfu-lite.inf"; DestDir: "{app}\treiber"; Flags: ignoreversion
Source: "treiber-win7\ausgabe\simplevna-dfu-lite.cat"; DestDir: "{app}\treiber"; Flags: ignoreversion
Source: "treiber-win7\ausgabe\treiber-binden-lite.ps1"; DestDir: "{app}\treiber"; Flags: ignoreversion
Source: "treiber-win7\treiber-installieren.bat"; DestDir: "{app}\treiber"; Flags: ignoreversion; Check: AltesWindows
Source: "treiber-win7\treiber-binden.ps1"; DestDir: "{app}\treiber"; Flags: ignoreversion; Check: AltesWindows
#endif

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

function SchonDa: Boolean;
var
  Schluessel: String;
begin
  Schluessel := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#Kennung}}_is1';
  Result := RegKeyExists(HKCU, Schluessel) or RegKeyExists(HKLM, Schluessel);
end;

var
  AltOrdner: String;
  HelferCode: Integer;
  RueckSeite: TInputOptionWizardPage;

// Zustimmung zur anonymen Rückmeldung: eine Option auf der vorhandenen Zustimmungsfolge (nach der Lizenz), vorgewählt und abwählbar.
// Das Ergebnis steht in %APPDATA%\SimpleVNA\rueckmeldung.txt ("an" oder "aus"); das Programm liest es.
procedure InitializeWizard;
begin
  RueckSeite := CreateInputOptionPage(wpLicense, CustomMessage('RueckTitel'), CustomMessage('RueckUnter'),
                                      CustomMessage('RueckText'), False, False);
  RueckSeite.Add(CustomMessage('RueckHaken'));
  RueckSeite.Values[0] := True;
end;

procedure RueckmeldungSpeichern;
var
  Datei: String;
begin
  Datei := ExpandConstant('{userappdata}\SimpleVNA\rueckmeldung.txt');
  if WizardSilent then
  begin
    if ExpandConstant('{param:RUECKMELDUNG|}') = '' then Exit;   // stilles Update: keine Entscheidung treffen, das Programm fragt einmal
    ForceDirectories(ExtractFilePath(Datei));
    if ExpandConstant('{param:RUECKMELDUNG|0}') = '1' then SaveStringToFile(Datei, 'an', False) else SaveStringToFile(Datei, 'aus', False);
    Exit;
  end;
  if SchonDa then Exit;   // Drueberinstallieren: Seite war uebersprungen, die fruehere Entscheidung bleibt (sonst fragt das Programm einmal)
  ForceDirectories(ExtractFilePath(Datei));
  if RueckSeite.Values[0] then SaveStringToFile(Datei, 'an', False) else SaveStringToFile(Datei, 'aus', False);
end;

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
  if (Alt = '') or (CompareText(ExtractFileName(Alt), 'Easy-VNA') = 0) or (Pos('\appdata\', Lowercase(Alt)) > 0) then
    Result := ExpandConstant('{autopf}\SimpleVNA')
  else
    Result := Alt;
end;

// Windows 10 und neuer: Fassung mit Python 3.12 / Qt 6. Windows 7 SP1 und 8/8.1: Classic-Fassung (Python 3.8 / Qt 5.15).
function NeuesWindows: Boolean;
begin
  Result := GetWindowsVersion >= $0A000000;
end;

function AltesWindows: Boolean;
begin
  Result := not NeuesWindows;
end;

function InitializeSetup: Boolean;
var
  Zeil: String;
  V: TWindowsVersion;
begin
  Zeil := Chr(13) + Chr(10);
  GetWindowsVersionEx(V);
#ifdef HatWin7
  // Windows 7 braucht das Service Pack 1 (und damit die Update-Grundlage fuer die mitgelieferte Laufzeit)
  if (not NeuesWindows) and (V.Major = 6) and (V.Minor = 1) and (V.ServicePackMajor < 1) then
  begin
    MsgBox('Auf Windows 7 braucht SimpleVNA das Service Pack 1.' + Zeil + 'Bitte zuerst über Windows Update das Service Pack 1 installieren und diesen Installer dann noch einmal starten.' +
           Zeil + Zeil + '-----' + Zeil + Zeil + 'On Windows 7 SimpleVNA needs Service Pack 1.' + Zeil + 'Please install Service Pack 1 through Windows Update first, then run this installer again.' +
           Zeil + Zeil + 'Windows 7 SP1: https://support.microsoft.com/kb/976932', mbError, MB_OK);
    Result := False;
    Exit;
  end;
  // Windows 7/8 braucht fuer den USB-Treiber Administratorrechte. Statt mitten in der Installation noch einmal zu fragen,
  // bittet der Installer gleich am Anfang einmal darum (eine Windows-Rueckfrage) und laeuft dann in einem Zug durch.
  if (not NeuesWindows) and (not IsAdmin) and (not WizardSilent) then
  begin
    if ShellExec('runas', ExpandConstant('{srcexe}'), '/ALLUSERS /ELEVIERT ' + GetCmdTail, '', SW_SHOW, ewNoWait, HelferCode) then
    begin
      Result := False;   // die erhoehte Kopie uebernimmt
      Exit;
    end;
  end;
#else
  // SimpleVNA braucht Windows 10 oder neuer (Python 3.12 und Qt 6). Dieser Installer enthaelt keine Windows-7-Fassung.
  if not NeuesWindows then
  begin
    MsgBox('SimpleVNA läuft erst ab Windows 10.' + Zeil + 'Auf diesem Computer (Windows 7 oder 8) startet das Programm nicht, ' +
           'deshalb wird es nicht installiert.' + Zeil + Zeil + 'Was du tun kannst: SimpleVNA auf einem Rechner mit Windows 10 oder 11 benutzen. ' +
           'Dein Messgerät misst auch ohne PC-Programm. Mehr dazu: https://github.com/zentrog/SimpleVNA/blob/main/docs/INSTALLATION.md' +
           Zeil + Zeil + '-----' + Zeil + Zeil +
           'SimpleVNA needs Windows 10 or newer.' + Zeil + 'On this computer (Windows 7 or 8) the program does not start, so it will not be installed.' +
           Zeil + Zeil + 'What you can do: use SimpleVNA on a computer with Windows 10 or 11. Your instrument still measures on its own. ' +
           'More: https://github.com/zentrog/SimpleVNA/blob/main/docs/en/INSTALLATION.md', mbInformation, MB_OK);
    Result := False;
    Exit;
  end;
#endif
  AltOrdner := VorherigerOrdner;
  Result := True;
end;

// Ein noch laufendes SimpleVNA beendet der Installer selbst (sonst sind seine Dateien gesperrt). Der Benutzer muss nichts schliessen.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
  Alt: String;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM SimpleVNA.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(1500);
  // Eine fruehere Einzelplatz-Installation ("nur fuer mich", Eintrag im Benutzerkonto) wird still entfernt; Einstellungen, Kalibrierungen
  // und Firmware-Archiv bleiben erhalten. So gibt es danach genau eine Installation fuer alle Benutzer.
  if IsAdminInstallMode then
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#Kennung}}_is1', 'UninstallString', Alt) then
    begin
      Alt := RemoveQuotes(Alt);
      if FileExists(Alt) then
        Exec(Alt, '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES', '', SW_HIDE, ewWaitUntilTerminated, Code);
    end;
  Result := '';
end;

#ifdef HatTreiber
// Windows 7/8: USB-Treiber fuer die Geraete (sie haben dort keinen). Der Treiber ist mit einem eigenen Zertifikat signiert;
// dieses wird dafuer als vertrauenswuerdig eingetragen. Das aendert die Sicherheit des Rechners und geschieht nur mit Zustimmung.
procedure TreiberInstallieren;
var
  Zeil, Ordner: String;
  Code: Integer;
  Ja: Boolean;
begin
  Zeil := Chr(13) + Chr(10);
  Ordner := ExpandConstant('{app}\treiber');
  if WizardSilent then
    Ja := ExpandConstant('{param:TREIBER|0}') = '1'
  else
    Ja := MsgBox('Unter Windows 7 hat der NanoVNA-H4 (und LiteVNA 64) keinen USB-Treiber.' + Zeil + Zeil +
                 'SimpleVNA kann einen mitgelieferten Treiber installieren. Er ist mit einem eigenen Zertifikat signiert; dafür wird das Zertifikat "SimpleVNA USB-Treiber" ' +
                 'auf diesem Computer als vertrauenswürdig eingetragen (Stamm und Vertrauenswürdige Herausgeber). Das ist ein Eingriff in die Sicherheit des Computers.' + Zeil + Zeil +
                 'Treiber jetzt installieren?' + Zeil + Zeil + '-----' + Zeil + Zeil +
                 'On Windows 7 the device has no USB driver. SimpleVNA can install a bundled driver; it is signed with its own certificate, which is added as trusted on this computer. Install now?',
                 mbConfirmation, MB_YESNO) = IDYES;
  if Ja then
  begin
    if IsAdmin then
    begin
      Exec(ExpandConstant('{sys}\certutil.exe'), '-addstore -f Root "' + Ordner + '\SimpleVNA-Treiber.cer"', '', SW_HIDE, ewWaitUntilTerminated, Code);
      Exec(ExpandConstant('{sys}\certutil.exe'), '-addstore -f TrustedPublisher "' + Ordner + '\SimpleVNA-Treiber.cer"', '', SW_HIDE, ewWaitUntilTerminated, Code);
      // beide Treiber (Seriell + Update-Modus) und Umbinden schon angesteckter Geraete erledigt das mitgelieferte Skript
      Exec(ExpandConstant('{sys}\cmd.exe'), '/c ""' + Ordner + '\treiber-installieren.bat" /still"', '', SW_HIDE, ewWaitUntilTerminated, Code);
    end
    else if not ShellExec('runas', ExpandConstant('{sys}\cmd.exe'), '/c ""' + Ordner + '\treiber-installieren.bat" /still"', '', SW_HIDE, ewWaitUntilTerminated, Code) then
      if not WizardSilent then
        MsgBox('Der Treiber wurde nicht installiert, weil die Windows-Rückfrage (Benutzerkontensteuerung) nicht bestätigt wurde. Der Installer fragt dann beim nächsten Mal wieder.' + Zeil + Zeil +
               '-----' + Zeil + Zeil + 'The driver was not installed because the Windows prompt was not confirmed. Run the installer again to retry.', mbInformation, MB_OK);
  end;
end;
#endif

// Nach dem Umzug den alten Ordner Easy-VNA entfernen (nur dieser Name, Einstellungen liegen in %APPDATA%)
procedure CurStepChanged(CurStep: TSetupStep);
var
  SprachDatei: String;
begin
  // Wurde der Installer auf Englisch gefahren, startet auch das Programm englisch (die Flaggen im Programm aendern das jederzeit)
#ifdef HatTreiber
  if (CurStep = ssPostInstall) and AltesWindows then
    TreiberInstallieren;
#endif
  if (CurStep = ssPostInstall) and IsAdmin then
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
         '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\anschluss-helfer\einrichten.ps1') + '"', '', SW_HIDE, ewWaitUntilTerminated, HelferCode);
  if CurStep = ssPostInstall then
    RueckmeldungSpeichern;
  if CurStep = ssPostInstall then
    if ActiveLanguage = 'en' then
    begin
      SprachDatei := ExpandConstant('{userappdata}\SimpleVNA\sprache.txt');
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


// Beim Drueberinstallieren sind Verknuepfungen und Sprache schon entschieden. Die Ordnerwahl bleibt immer sichtbar (mit dem
// bisherigen Ordner vorbelegt), damit man den Installationsort jederzeit aendern kann.
function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := SchonDa and (PageID <> wpFinished) and (PageID <> wpSelectDir);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Code, I: Integer;
begin
  if (CurUninstallStep = usUninstall) and IsAdmin then
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
         '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\anschluss-helfer\entfernen.ps1') + '"', '', SW_HIDE, ewWaitUntilTerminated, Code);
  // Das eigene Zertifikat des USB-Treibers (nur wenn es eingetragen wurde) darf nach dem Deinstallieren nicht als vertrauenswuerdig
  // auf dem Rechner bleiben: nachfragen, stille Deinstallation entfernt es. Die Treiberpakete bleiben (sie schaden nicht und
  // andere Programme koennen dasselbe Geraet nutzen).
  if (CurUninstallStep = usUninstall) and IsAdmin then
    if Exec(ExpandConstant('{sys}\certutil.exe'), '-store Root "SimpleVNA USB-Treiber"', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0) then
      if UninstallSilent or (SuppressibleMsgBox('Das Zertifikat "SimpleVNA USB-Treiber" ist auf diesem Computer als vertrauenswuerdig eingetragen (fuer den mitgelieferten USB-Treiber). Jetzt wieder entfernen?' + #13#10 + #13#10 + '-----' + #13#10 + #13#10 + 'The certificate "SimpleVNA USB-Treiber" is trusted on this computer (for the bundled USB driver). Remove it now?', mbConfirmation, MB_YESNO, IDYES) = IDYES) then
      begin
        // certutil -delstore meldet auch ohne Treffer 0 (Win7): erst pruefen, ob noch einer da ist, und hoechstens 20 Runden
        I := 0;
        while (I < 20) and Exec(ExpandConstant('{sys}\certutil.exe'), '-store Root "SimpleVNA USB-Treiber"', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0) do
        begin
          Exec(ExpandConstant('{sys}\certutil.exe'), '-delstore Root "SimpleVNA USB-Treiber"', '', SW_HIDE, ewWaitUntilTerminated, Code);
          I := I + 1;
        end;
        I := 0;
        while (I < 20) and Exec(ExpandConstant('{sys}\certutil.exe'), '-store TrustedPublisher "SimpleVNA USB-Treiber"', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0) do
        begin
          Exec(ExpandConstant('{sys}\certutil.exe'), '-delstore TrustedPublisher "SimpleVNA USB-Treiber"', '', SW_HIDE, ewWaitUntilTerminated, Code);
          I := I + 1;
        end;
      end;
end;
