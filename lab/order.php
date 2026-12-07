<?php
// SQLi в ORDER BY: параметр sort подставляется в запрос как есть.
// easy   — текст ошибки виден всегда;
// medium — нужен debug=1, чтобы увидеть ошибку (инъекция работает);
// hard   — белый список колонок (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$con = vdb();
$sort = isset($_GET['sort']) ? $_GET['sort'] : 'id';
if ($p === 'hard') {
    if (!in_array($sort, array('id', 'owner'), true)) {
        echo "bad sort\n";
        exit;
    }
}
$res = @$con->query("select id, owner from notes order by " . $sort);
if (!$res) {
    $show = ($p === 'easy') || (isset($_GET['debug']) && $_GET['debug'] === '1');
    if ($show) {
        echo "sql error: " . $con->error . "\n";
        hit('order');
    } else {
        echo "error\n";
    }
    exit;
}
while ($r = $res->fetch_assoc()) {
    echo $r['id'] . ':' . $r['owner'] . "\n";
}
