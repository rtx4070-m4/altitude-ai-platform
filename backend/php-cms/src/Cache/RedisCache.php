<?php
declare(strict_types=1);
namespace Apex\CMS\Cache;
class RedisCache {
    private \Redis $r;
    private string $pfx;
    private int $ttl;
    public function __construct(array $cfg) {
        $this->r = new \Redis();
        $this->r->connect($cfg['host'], $cfg['port'] ?? 6379);
        if (!empty($cfg['password'])) $this->r->auth($cfg['password']);
        $this->pfx = $cfg['prefix'] ?? '';
        $this->ttl = $cfg['ttl'] ?? 300;
    }
    public function get(string $k): mixed { $v = $this->r->get($this->pfx.$k); return $v === false ? null : unserialize($v); }
    public function set(string $k, mixed $v, ?int $ttl = null): void { $this->r->setex($this->pfx.$k, $ttl ?? $this->ttl, serialize($v)); }
    public function increment(string $k, int $w): int { $key=$this->pfx.$k; $n=$this->r->incr($key); if ($n===1) $this->r->expire($key,$w); return $n; }
}
