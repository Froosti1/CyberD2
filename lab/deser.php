<?php
// Небезопасная десериализация: unserialize() на пользовательских данных.
// easy/medium — объект принимается, __destruct пишет файл;
// hard        — блокируется признак объекта 'O:' (закрыто).
require __DIR__ . '/_lib.php';

class Note
{
    public $path;
    public $content;

    public function __destruct()
    {
        if ($this->path && $this->content) {
            @file_put_contents($this->path, $this->content);
        }
    }
}

$p = profile();
$d = isset($_GET['data']) ? $_GET['data'] : '';
if ($d === '') {
    echo "usage: data=base64(serialized)\n";
    exit;
}
$raw = base64_decode($d);
if ($p === 'hard' && strpos($raw, 'O:') !== false) {
    echo "blocked\n";
    exit;
}
$o = @unserialize($raw);
if (is_object($o)) {
    echo "object accepted\n";
    hit('deser');
    echo flagtext('deser') . "\n";
} else {
    echo "no object\n";
}
