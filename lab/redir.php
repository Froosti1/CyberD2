<?php
// Open redirect: адрес берётся из параметра без проверки хоста.
// easy   — любой адрес;
// medium — только значения, начинающиеся с '/';
// hard   — только '/' без '//' и без схемы (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$n = isset($_GET['next']) ? $_GET['next'] : '/';
if ($p === 'easy') {
    header('Location: ' . $n);
    if (stripos($n, 'http') === 0) {
        hit('redir');
    }
    exit;
}
if (strpos($n, '/') !== 0 || strpos($n, '//') === 0) {
    echo "blocked\n";
    exit;
}
if ($p === 'medium') {
    header('Location: ' . $n);
    hit('redir');
    exit;
}
header('Location: ' . $n);
