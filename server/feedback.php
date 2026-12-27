<?php
// Nimmt Rueckmeldungen aus SimpleVNA entgegen und stellt sie per Mail zu. GPL v3 oder neuer.
// Kein Passwort noetig: der Webspace verschickt selbst. Empfaenger ist fest eingetragen.
const ZIEL = 'simplevna@do1anb.de';
const JE_STUNDE = 5;    // je Absenderadresse
const JE_TAG = 100;     // insgesamt

header('Content-Type: application/json; charset=utf-8');
header('X-Content-Type-Options: nosniff');

function ende(int $code, string $text = ''): void {
    http_response_code($code);
    echo json_encode(['ok' => $code === 200, 'fehler' => $text], JSON_UNESCAPED_UNICODE);
    exit;
}

function feld(array $d, string $name, int $max): string {
    $v = isset($d[$name]) && is_string($d[$name]) ? trim($d[$name]) : '';
    if (strlen($v) > $max) ende(413, 'Der Text ist zu lang.');
    return str_replace("\0", '', $v);
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') ende(405, 'Nur fuer SimpleVNA.');
$roh = file_get_contents('php://input', false, null, 0, 40001);
if (strlen($roh) > 40000) ende(413, 'Der Text ist zu lang.');
$d = json_decode($roh, true);
if (!is_array($d) || ($d['programm'] ?? '') !== 'SimpleVNA') ende(400, 'Ungueltige Anfrage.');

$art = feld($d, 'art', 40);
$text = feld($d, 'text', 20000);
$name = feld($d, 'name', 400);
$mail = feld($d, 'mail', 250);
$technik = feld($d, 'technik', 2000);
if (strlen($text) < 5) ende(400, 'Bitte etwas mehr schreiben.');
if (!in_array($art, ['Fehler', 'Idee', 'Frage', 'Lob'], true)) $art = 'Frage';
if ($mail !== '' && (preg_match('/[\r\n]/', $mail) || !filter_var($mail, FILTER_VALIDATE_EMAIL))) {
    ende(400, 'Die E-Mail-Adresse stimmt nicht.');
}

// Bremse gegen Missbrauch; gespeichert wird nur eine Pruefsumme der Internetadresse, hoechstens einen Tag
$datei = fopen(sys_get_temp_dir() . '/simplevna_' . md5(__DIR__) . '.json', 'c+');
if ($datei && flock($datei, LOCK_EX)) {
    $liste = json_decode(stream_get_contents($datei), true) ?: [];
    $jetzt = time();
    $liste = array_values(array_filter($liste, fn($e) => $e[0] > $jetzt - 86400));
    // Geheimer Zufallswert, legt sich beim ersten Aufruf selbst an (nicht im Webordner, nicht im Quelltext).
    // Ohne ihn liesse sich die Pruefsumme durch Ausprobieren aller IPv4-Adressen zurueckrechnen.
    $salzdatei = sys_get_temp_dir() . '/simplevna_salz_' . md5(__DIR__);
    $salz = @file_get_contents($salzdatei);
    if (!$salz || strlen($salz) < 32) {
        $salz = bin2hex(random_bytes(32));
        @file_put_contents($salzdatei, $salz, LOCK_EX);
        @chmod($salzdatei, 0600);
    }
    $wer = hash_hmac('sha256', $_SERVER['REMOTE_ADDR'] ?? '', $salz);
    $meine = count(array_filter($liste, fn($e) => $e[1] === $wer && $e[0] > $jetzt - 3600));
    if ($meine >= JE_STUNDE || count($liste) >= JE_TAG) ende(429, 'Gerade zu viele Meldungen. Bitte spaeter noch einmal.');
    $liste[] = [$jetzt, $wer];
    ftruncate($datei, 0);
    rewind($datei);
    fwrite($datei, json_encode($liste));
    flock($datei, LOCK_UN);
}

$inhalt = "Art: $art\nName/Rufzeichen: " . ($name ?: '-') . "\nAntwort an: " . ($mail ?: '-')
    . "\n\n$text\n\n--- Technische Angaben ---\n" . ($technik ?: 'nicht mitgeschickt') . "\n";
$kopf = ['From: SimpleVNA <' . ZIEL . '>', 'MIME-Version: 1.0', 'Content-Type: text/plain; charset=utf-8',
         'Content-Transfer-Encoding: base64'];
if ($mail !== '') $kopf[] = 'Reply-To: ' . $mail;
$betreff = '=?UTF-8?B?' . base64_encode("SimpleVNA Rueckmeldung: $art") . '?=';
if (!mail(ZIEL, $betreff, chunk_split(base64_encode($inhalt)), implode("\r\n", $kopf), '-f ' . ZIEL)) {
    ende(500, 'Der Server konnte die Mail nicht verschicken.');
}
ende(200);
