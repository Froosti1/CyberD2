<?php
// Внутренняя страница для SSRF: снаружи недоступна по замыслу,
// но сервер её достаёт сам.
require __DIR__ . '/_lib.php';
echo flagtext('ssrf') . "\n";
echo "internal only\n";
