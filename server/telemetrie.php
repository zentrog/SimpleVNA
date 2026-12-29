<?php
// Nimmt die anonyme Geraete- und Programmrueckmeldung aus SimpleVNA entgegen. GPL v3 oder neuer.
// Speichert NUR die erlaubten Felder, ohne IP-Adresse, ohne Nutzerkennung. Eine Zeile je Ereignis (JSON Lines).
// Der Datenordner bekommt beim ersten Aufruf eine .htaccess "alles verboten"; trotzdem pruefen: Datei darf nicht abrufbar sein.
const JE_STUNDE = 60;     // je Absenderadresse (gespeichert wird nur eine gesalzene Pruefsumme, hoechstens einen Tag)
const JE_TAG = 5000;      // insgesamt
const MAX_BYTES = 6000;
const MAX_DATEI = 20000000;

header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');

function ende(int $code, string $text = ''): void {
    http_response_code($code);
    echo json_encode(['ok' => $code === 200, 'fehler' => $text], JSON_UNESCAPED_UNICODE);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') ende(405, 'Nur fuer SimpleVNA.');
$roh = file_get_contents('php://input', false, null, 0, MAX_BYTES + 1);
if (strlen($roh) > MAX_BYTES) ende(413, 'Zu gross.');
$d = json_decode($roh, true);
if (!is_array($d) || ($d['programm'] ?? '') !== 'SimpleVNA') ende(400, 'Ungueltige Anfrage.');

// Nur diese Felder werden uebernommen (Name => Typ). Alles andere wird verworfen.
$erlaubt = [
    'ereignis' => 's', 'ok' => 'b', 'fehler' => 's', 'modell' => 's', 'usb' => 's', 'firmware' => 's', 'firmware_art' => 's',
    'profil' => 's', 'kandidaten' => 's', 'quelle' => 's', 'nach' => 's',
    'version' => 's', 'variante' => 's', 'sprache' => 's', 'system' => 's', 'systemversion' => 's', 'architektur' => 's',
    'python' => 's', 'qt' => 's',
    'kal_art' => 's', 'kit' => 's', 'gueltig' => 'b', 'zwei_port' => 'b', 'punkte' => 'i', 'von_hz' => 'i', 'bis_hz' => 'i',
    'open_median' => 'f', 'open_streuung' => 'f', 'short_median' => 'f', 'short_streuung' => 'f',
    'load_median' => 'f', 'load_streuung' => 'f', 'pruefung' => 's',
];
$satz = [];
foreach ($erlaubt as $name => $typ) {
    if (!array_key_exists($name, $d) || $d[$name] === null) continue;
    $v = $d[$name];
    if ($typ === 's' && is_string($v)) $satz[$name] = substr(preg_replace('/[\x00-\x1F\x7F]/u', ' ', $v), 0, 120);
    elseif ($typ === 'b' && is_bool($v)) $satz[$name] = $v;
    elseif ($typ === 'i' && is_int($v)) $satz[$name] = $v;
    elseif ($typ === 'f' && (is_float($v) || is_int($v))) $satz[$name] = (float)$v;
}
// Register des Geraets: kleine Textpaare
if (isset($d['register']) && is_array($d['register'])) {
    $r = [];
    foreach (array_slice($d['register'], 0, 12, true) as $k => $v) {
        if (is_string($k) && (is_string($v) || is_numeric($v))) $r[substr($k, 0, 30)] = substr((string)$v, 0, 40);
    }
    if ($r) $satz['register'] = $r;
}
if (!in_array($satz['ereignis'] ?? '', ['verbinden', 'kalibrierung', 'aufspielen', 'unbekannt'], true)) ende(400, 'Ungueltig.');

$ordner = __DIR__ . '/daten-telemetrie';
if (!is_dir($ordner)) {
    @mkdir($ordner, 0700, true);
    @file_put_contents($ordner . '/.htaccess', "Require all denied\nDeny from all\n");
    @file_put_contents($ordner . '/index.html', '');
}

// Bremse gegen Missbrauch: gesalzene Pruefsumme der Adresse, nur im Zwischenspeicher, hoechstens einen Tag
$datei = fopen(sys_get_temp_dir() . '/simplevna_tele_' . md5(__DIR__) . '.json', 'c+');
if ($datei && flock($datei, LOCK_EX)) {
    $liste = json_decode(stream_get_contents($datei), true) ?: [];
    $jetzt = time();
    $liste = array_values(array_filter($liste, fn($e) => $e[0] > $jetzt - 86400));
    $salzdatei = sys_get_temp_dir() . '/simplevna_salz_' . md5(__DIR__);
    $salz = @file_get_contents($salzdatei);
    if (!$salz || strlen($salz) < 32) {
        $salz = bin2hex(random_bytes(32));
        @file_put_contents($salzdatei, $salz, LOCK_EX);
        @chmod($salzdatei, 0600);
    }
    $wer = hash_hmac('sha256', $_SERVER['REMOTE_ADDR'] ?? '', $salz);
    $meine = count(array_filter($liste, fn($e) => $e[1] === $wer && $e[0] > $jetzt - 3600));
    if ($meine >= JE_STUNDE || count($liste) >= JE_TAG) ende(429, 'Gerade zu viele Meldungen.');
    $liste[] = [$jetzt, $wer];
    ftruncate($datei, 0);
    rewind($datei);
    fwrite($datei, json_encode($liste));
    flock($datei, LOCK_UN);
}

$ziel = $ordner . '/telemetrie.jsonl';
if (is_file($ziel) && filesize($ziel) > MAX_DATEI) ende(507, 'Voll.');
$satz['empfangen'] = gmdate('Y-m-d');   // nur das Datum, keine Uhrzeit
if (@file_put_contents($ziel, json_encode($satz, JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX) === false) {
    ende(500, 'Konnte nicht speichern.');
}
ende(200);
