<?php
// Слепая SQLi: ответ только «exists» или «missing».
// easy   — без фильтра;
// medium — блокируется апостроф, числовые выражения проходят;
// hard   — параметр приводится к int (закрыто).
require __DIR__ . '/_lib.php';
$p = profile();
$id = isset($_GET['id']) ? $_GET['id'] : '1';
if ($p === 'hard') {
    // Блокируются пробельные символы и слово AND; комментарии и && проходят.
    if (preg_match('/\s/i', $id) || stripos($id, 'and') !== false) {
        echo "blocked\n";
        exit;
    }
} elseif ($p === 'medium' && strpos($id, "'") !== false) {
    echo "blocked\n";
    exit;
}
$con = vdb();
$res = @$con->query("select secret from flags where id=" . $id . " limit 1");
if ($res && $res->fetch_assoc()) {
    echo "exists\n";
    if (stripos($id, 'select') !== false || stripos($id, 'and') !== false
        || strpos($id, '&&') !== false || strpos($id, '||') !== false) {
        hit('blind');
        echo flagtext('blind') . "\n";
    }
} else {
    echo "missing\n";
}
