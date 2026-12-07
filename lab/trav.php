<?php
// Path traversal: чтение файла по параметру.
// easy   — путь как есть;
// medium — вырезается только '../', абсолютный путь проходит;
// hard   — только basename внутри каталога docs (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$f = isset($_GET['file']) ? $_GET['file'] : 'welcome.txt';
if ($p === 'easy') {
    $path = $f;
} elseif ($p === 'medium') {
    $path = str_replace('../', '', $f);
} else {
    if (strpos($f, '..') !== false || strpos($f, '/') !== false) {
        echo "blocked\n";
        exit;
    }
    $path = '/opt/vulnlab/docs/' . $f;
}
if (is_file($path)) {
    echo file_get_contents($path);
} else {
    echo "no file\n";
}
