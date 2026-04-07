<?php
declare(strict_types=1);
namespace Apex\CMS;
class Response {
    private int $status; private array $headers; private string $body; private array $flash = [];
    private function __construct(string $body, int $status = 200, array $headers = []) { $this->body=$body; $this->status=$status; $this->headers=$headers; }
    public static function json(mixed $data, int $status = 200): self {
        return new self(json_encode($data, JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES), $status, ['Content-Type'=>'application/json']);
    }
    public static function redirect(string $url): self {
        return new self('', 302, ['Location' => $url]);
    }
    public function withFlash(string $type, string $msg): self { $_SESSION['flash'][$type] = $msg; return $this; }
    public function send(): void {
        http_response_code($this->status);
        foreach ($this->headers as $k => $v) header("$k: $v");
        echo $this->body;
    }
}
