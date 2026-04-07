<?php declare(strict_types=1); namespace Apex\CMS;
class View {
    public static function render(string $template, array $data = []): Response {
        extract($data);
        $tplPath = dirname(__DIR__) . '/templates/' . str_replace('.', '/', $template) . '.php';
        if (!file_exists($tplPath)) return Response::json(['page' => $template, 'data' => $data]);
        ob_start();
        include $tplPath;
        return new Response(ob_get_clean());
    }
}
// Make Response constructible from View
class Response extends \Apex\CMS\Response {
    public function __construct(string $body, int $status = 200, array $headers = []) {
        parent::__construct($body, $status, $headers);
    }
}
