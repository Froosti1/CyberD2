<?php
// XXE: XML разбирается с LIBXML_NOENT.
// easy   — без фильтра;
// medium — блокируется строка SYSTEM;
// hard   — блокируются SYSTEM и ENTITY (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$xml = isset($_POST['xml']) ? $_POST['xml'] : '';
if ($xml === '') {
    echo "usage: POST xml=<xml>\n";
    exit;
}
if ($p === 'medium' && stripos($xml, 'SYSTEM') !== false) {
    echo "blocked\n";
    exit;
}
if ($p === 'hard' && (stripos($xml, 'SYSTEM') !== false || stripos($xml, 'ENTITY') !== false)) {
    echo "blocked\n";
    exit;
}
libxml_disable_entity_loader(false);
$doc = @simplexml_load_string($xml, 'SimpleXMLElement', LIBXML_NOENT);
if ($doc === false) {
    echo "parse error\n";
    exit;
}
echo (string)$doc . "\n";
