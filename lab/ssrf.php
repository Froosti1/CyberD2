<?php
// SSRF: сервер сам загружает адрес из параметра.
// easy   — без фильтра;
// medium — блокируется подстрока 127.0.0.1 (проходит localhost, 127.1, decimal);
// hard   — блокируются 127. и localhost (проходит decimal-IP 2130706433).
require __DIR__ . '/_lib.php';
$p = profile();
$u = isset($_GET['url']) ? $_GET['url'] : '';
if ($u === '') {
    echo "usage: url=http://...\n";
    exit;
}
if (!preg_match('#^https?://#i', $u)) {
    echo "only http(s)\n";
    exit;
}
if ($p === 'medium' && stripos($u, '127.0.0.1') !== false) {
    echo "blocked\n";
    exit;
}
if ($p === 'hard'
    && (stripos($u, '127.') !== false || stripos($u, 'localhost') !== false)) {
    echo "blocked\n";
    exit;
}
$ctx = stream_context_create(array('http' => array('timeout' => 5)));
$body = @file_get_contents($u, false, $ctx);
if ($body === false) {
    echo "fetch failed\n";
    exit;
}
echo $body;
