<?php
declare(strict_types=1);
namespace Apex\CMS\Middleware;
use Apex\CMS\Request;
use Apex\CMS\Cache\RedisCache;
class RateLimitMiddleware {
    public function __construct(private RedisCache $cache, private int $maxReq = 60, private int $window = 60) {}
    public function handle(Request $req): void {
        $key   = 'ratelimit:' . ($_SERVER['REMOTE_ADDR'] ?? 'unknown');
        $count = $this->cache->increment($key, $this->window);
        if ($count > $this->maxReq) {
            http_response_code(429);
            header('Retry-After: ' . $this->window);
            echo json_encode(['error' => 'Rate limit exceeded']);
            exit;
        }
    }
}
