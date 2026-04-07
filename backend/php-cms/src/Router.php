<?php
declare(strict_types=1);
namespace Apex\CMS;
use Apex\CMS\Exceptions\NotFoundException;
class Router {
    private array $routes = [];
    public function get(string $path, callable|array $handler): void  { $this->add('GET',    $path, $handler); }
    public function post(string $path, callable|array $handler): void { $this->add('POST',   $path, $handler); }
    public function put(string $path, callable|array $handler): void  { $this->add('PUT',    $path, $handler); }
    public function delete(string $path, callable|array $handler): void { $this->add('DELETE', $path, $handler); }
    public function group(string $prefix, callable $cb, array $middleware = []): void {
        $sub = new self(); $cb($sub);
        foreach ($sub->routes as $route) {
            $route['path']       = $prefix . $route['path'];
            $route['middleware'] = array_merge($middleware, $route['middleware']);
            $this->routes[]      = $route;
        }
    }
    private function add(string $method, string $path, mixed $handler): void {
        $this->routes[] = ['method'=>$method,'path'=>$path,'handler'=>$handler,'middleware'=>[]];
    }
    public function dispatch(Request $request): Response {
        $uri    = strtok($_SERVER['REQUEST_URI'] ?? '/', '?');
        $method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
        foreach ($this->routes as $route) {
            $pattern = preg_replace('/\{[a-z_]+\}/', '([^/]+)', $route['path']);
            if ($route['method'] !== $method && !($method === 'POST' && $route['method'] === 'PUT')) continue;
            if (!preg_match('#^'.$pattern.'$#', $uri, $matches)) continue;
            array_shift($matches);
            $handler = $route['handler'];
            if (is_array($handler)) { [$class, $method_name] = $handler; $inst = new $class(); return $inst->$method_name($request, ...$matches); }
            return $handler($request, ...$matches);
        }
        throw new NotFoundException("Route not found: $uri");
    }
}
