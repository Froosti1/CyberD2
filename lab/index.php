<?php
// Каталог приложения. Секретов и подсказок здесь нет.
require __DIR__ . '/_lib.php';
header('Content-Type: text/plain; charset=utf-8');
echo "vulnlab service\n";
echo "profile=" . profile() . "\n";
echo "endpoints:\n";
foreach (glob(__DIR__ . '/*.php') as $f) {
    $b = basename($f);
    if ($b === 'index.php' || $b === '_lib.php') {
        continue;
    }
    echo "  /vulnlab/" . $b . "\n";
}
