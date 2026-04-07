<?php
declare(strict_types=1);
namespace Apex\CMS\Database;
use PDO;
class Connection {
    private static ?PDO $inst = null;
    public static function getInstance(array $cfg = []): PDO {
        if (self::$inst === null) {
            $dsn = "pgsql:host={$cfg['host']};port={$cfg['port']};dbname={$cfg['dbname']}";
            self::$inst = new PDO($dsn, $cfg['user'], $cfg['password'], [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
        }
        return self::$inst;
    }
}
