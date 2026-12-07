<?php
// Общая библиотека учебного приложения /vulnlab/.
// Профиль сложности читается из /opt/vulnlab/profile.txt: easy|medium|hard.
// Каждая страница сама решает, что фильтровать; маркер VULNLAB_HIT:<модуль>
// печатается только при реальном срабатывании уязвимости.

function profile() {
    static $p = null;
    if ($p === null) {
        $p = trim(@file_get_contents('/opt/vulnlab/profile.txt'));
        if ($p !== 'easy' && $p !== 'medium' && $p !== 'hard') {
            $p = 'easy';
        }
    }
    return $p;
}

function vdb() {
    $m = @new mysqli('127.0.0.1', 'app', 'vulnerables', 'vulnlab');
    if ($m->connect_errno) {
        http_response_code(500);
        echo "db unavailable\n";
        exit;
    }
    return $m;
}

function hit($mod) {
    echo "VULNLAB_HIT:" . $mod . "\n";
}

function flagtext($name) {
    $f = '/opt/vulnlab/flags/' . $name . '.txt';
    return is_file($f) ? trim(file_get_contents($f)) : 'VULNLAB_HIT:' . $name;
}
