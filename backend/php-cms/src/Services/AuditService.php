<?php
declare(strict_types=1);
namespace Apex\CMS\Services;
use PDO;
class AuditService {
    public function __construct(private PDO $db) {}
    public function log(string $action, string $resource, string $id, $old, $new, $req): void {
        try {
            $stmt = $this->db->prepare("INSERT INTO audit_log (action, resource_type, resource_id, new_values) VALUES (?,?,?,?)");
            $stmt->execute([$action, $resource, $id, json_encode($new)]);
        } catch (\Throwable) {}
    }
}
