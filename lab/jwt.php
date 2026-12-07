<?php
// JWT: alg=none принимается как валидный токен с ролью admin.
// easy/medium — none проходит;
// hard        — none отклоняется, проверяется только HS256 (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$t = isset($_GET['token']) ? $_GET['token'] : '';
$parts = explode('.', $t);
if (count($parts) !== 3) {
    echo "bad token\n";
    exit;
}
$b64 = function ($s) {
    return base64_decode(strtr($s, '-_', '+/'));
};
$hdr = json_decode($b64($parts[0]), true);
$pl = json_decode($b64($parts[1]), true);
if (!is_array($hdr) || !is_array($pl)) {
    echo "bad token\n";
    exit;
}
$alg = strtolower(isset($hdr['alg']) ? $hdr['alg'] : '');
$role = isset($pl['role']) ? $pl['role'] : '';
if ($alg === 'none' && $p !== 'hard') {
    if ($role === 'admin') {
        echo "welcome admin\n";
        hit('jwt');
        echo flagtext('jwt') . "\n";
    } else {
        echo "not admin\n";
    }
    exit;
}
if ($alg === 'hs256') {
    $sig = hash_hmac('sha256', $parts[0] . '.' . $parts[1], 'secret', true);
    $got = $b64($parts[2]);
    if (hash_equals($sig, $got) && $role === 'admin') {
        echo "welcome admin\n";
        if ($p === 'hard') {
            // На hard alg=none отклонён, но секрет 'secret' подбирается
            // по словарю: подпись таким ключом — тоже уязвимость.
            hit('jwt');
            echo flagtext('jwt') . "\n";
        }
    } else {
        echo "bad signature\n";
    }
    exit;
}
echo "bad token\n";
