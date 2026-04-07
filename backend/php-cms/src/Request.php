<?php
declare(strict_types=1);
namespace Apex\CMS;
class Request {
    private array $query; private array $body; private array $files; private array $headers; private ?object $_user = null;
    private function __construct(array $q, array $b, array $f, array $h) { $this->query=$q; $this->body=$b; $this->files=$f; $this->headers=$h; }
    public static function fromGlobals(): self { return new self($_GET, $_POST, $_FILES, getallheaders() ?: []); }
    public function query(string $key, mixed $default = null): mixed { return $this->query[$key] ?? $default; }
    public function all(): array { return array_merge($this->query, $this->body); }
    public function file(string $key): ?array { return $this->files[$key] ?? null; }
    public function getUri(): string { return $_SERVER['REQUEST_URI'] ?? '/'; }
    public function expectsJson(): bool { return str_contains($this->headers['Accept'] ?? '', 'application/json') || str_contains($this->headers['Content-Type'] ?? '', 'application/json'); }
    public function user(): ?object { return $this->_user; }
    public function setUser(object $user): void { $this->_user = $user; }
}
