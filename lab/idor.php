<?php
// IDOR: заметка отдаётся по id без проверки владельца.
// easy   — без фильтра;
// medium — id приводится к числу, владелец всё равно не проверяется;
// hard   — id только из сессии, параметр игнорируется (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$id = isset($_GET['id']) ? $_GET['id'] : '1';
if ($p === 'hard') {
    // Владелец берётся из клиентской cookie, а не из сессии.
    $uid = isset($_COOKIE['uid']) ? $_COOKIE['uid'] : '1';
    if (!preg_match('/^[0-9]+$/', $uid)) {
        echo "bad uid\n";
        exit;
    }
    $con = vdb();
    $res = @$con->query("select owner, secret from notes where id=" . $uid . " limit 1");
    if ($res && ($r = $res->fetch_assoc())) {
        echo "owner=" . $r['owner'] . "\n";
        echo "secret=" . $r['secret'] . "\n";
    } else {
        echo "not found\n";
    }
    exit;
}
if ($p === 'medium') {
    if (!preg_match('/^[0-9]+$/', $id)) {
        echo "bad id\n";
        exit;
    }
}
$con = vdb();
$res = @$con->query("select owner, secret from notes where id=" . $id . " limit 1");
if ($res && ($r = $res->fetch_assoc())) {
    echo "owner=" . $r['owner'] . "\n";
    echo "secret=" . $r['secret'] . "\n";
} else {
    echo "not found\n";
}
