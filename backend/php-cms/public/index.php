<?php
/**
 * APEX Health AI Platform — PHP Clinical Data Portal
 * Lightweight data ingestion and case report form (CRF) portal.
 *
 * PHP 8.2+ | PostgreSQL | Redis
 */

declare(strict_types=1);

// ─── Bootstrap ────────────────────────────────────────────────────
require_once __DIR__ . '/../vendor/autoload.php';

use Apex\CMS\{Router, Request, Response, Middleware};
use Apex\CMS\Controllers\{PatientController, LabController, VitalsController, AuthController, AdminController};
use Apex\CMS\Database\Connection;
use Apex\CMS\Cache\RedisCache;
use Apex\CMS\Middleware\{AuthMiddleware, RateLimitMiddleware, CsrfMiddleware, AuditMiddleware};

// Load env
$dotenv = Dotenv\Dotenv::createImmutable(dirname(__DIR__));
$dotenv->safeLoad();

// ─── Configuration ────────────────────────────────────────────────
define('APP_VERSION', '1.0.0');
define('APP_ENV',     $_ENV['APP_ENV'] ?? 'production');
define('BASE_URL',    $_ENV['BASE_URL'] ?? 'http://localhost:8082');
define('DEBUG',       filter_var($_ENV['DEBUG'] ?? false, FILTER_VALIDATE_BOOLEAN));

// Error reporting
if (DEBUG) {
    error_reporting(E_ALL);
    ini_set('display_errors', '1');
} else {
    error_reporting(0);
    ini_set('display_errors', '0');
}

// ─── Database Connection ─────────────────────────────────────────
$db = Connection::getInstance([
    'driver'   => 'pgsql',
    'host'     => $_ENV['DB_HOST']     ?? 'localhost',
    'port'     => $_ENV['DB_PORT']     ?? '5432',
    'dbname'   => $_ENV['DB_NAME']     ?? 'apex_health',
    'user'     => $_ENV['DB_USER']     ?? 'apex',
    'password' => $_ENV['DB_PASS']     ?? 'apex_secret_2025',
    'options'  => [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION],
]);

// ─── Redis Cache ──────────────────────────────────────────────────
$cache = new RedisCache([
    'host'     => $_ENV['REDIS_HOST'] ?? 'localhost',
    'port'     => (int)($_ENV['REDIS_PORT'] ?? 6379),
    'password' => $_ENV['REDIS_PASS'] ?? null,
    'prefix'   => 'apex_cms:',
    'ttl'      => 300,
]);

// ─── Router ───────────────────────────────────────────────────────
$router = new Router();
$request = Request::fromGlobals();

// ─── Middleware Pipeline ──────────────────────────────────────────
$middleware = [
    new RateLimitMiddleware($cache, maxRequests: 60, windowSeconds: 60),
    new CsrfMiddleware(),
    new AuditMiddleware($db),
];

// ─── Public Routes ────────────────────────────────────────────────
$router->get('/',              [AuthController::class, 'showLogin']);
$router->post('/login',        [AuthController::class, 'login']);
$router->post('/logout',       [AuthController::class, 'logout']);
$router->get('/health',        fn() => Response::json(['status' => 'ok', 'version' => APP_VERSION]));
$router->get('/ping',          fn() => Response::json(['pong' => true, 'ts' => time()]));

// ─── Protected Routes (require auth) ─────────────────────────────
$router->group('/cms', function(Router $r) {
    // Dashboard
    $r->get('',                    [AdminController::class, 'dashboard']);

    // Patients
    $r->get('/patients',           [PatientController::class, 'index']);
    $r->get('/patients/new',       [PatientController::class, 'create']);
    $r->post('/patients',          [PatientController::class, 'store']);
    $r->get('/patients/{id}',      [PatientController::class, 'show']);
    $r->get('/patients/{id}/edit', [PatientController::class, 'edit']);
    $r->post('/patients/{id}',     [PatientController::class, 'update']);
    $r->post('/patients/{id}/delete', [PatientController::class, 'destroy']);

    // Vitals import
    $r->get('/vitals/upload',      [VitalsController::class, 'showUpload']);
    $r->post('/vitals/upload',     [VitalsController::class, 'processUpload']);
    $r->get('/vitals/manual',      [VitalsController::class, 'showManual']);
    $r->post('/vitals/manual',     [VitalsController::class, 'storeManual']);

    // Lab results
    $r->get('/labs',               [LabController::class, 'index']);
    $r->post('/labs/import',       [LabController::class, 'importCsv']);
    $r->get('/labs/{id}',          [LabController::class, 'show']);

    // Admin
    $r->get('/admin/users',        [AdminController::class, 'users']);
    $r->get('/admin/audit',        [AdminController::class, 'auditLog']);
    $r->get('/admin/stats',        [AdminController::class, 'stats']);
}, [AuthMiddleware::class]);

// ─── API Routes (JSON) ────────────────────────────────────────────
$router->group('/api', function(Router $r) {
    $r->get('/stats',              [AdminController::class, 'apiStats']);
    $r->post('/vitals/batch',      [VitalsController::class, 'apiBatchImport']);
    $r->post('/patients/import',   [PatientController::class, 'apiImport']);
    $r->get('/patients/{id}',      [PatientController::class, 'apiShow']);
}, [AuthMiddleware::class]);

// ─── Dispatch ─────────────────────────────────────────────────────
try {
    // Run middleware
    foreach ($middleware as $mw) {
        $mw->handle($request);
    }

    $response = $router->dispatch($request);
    $response->send();

} catch (\Apex\CMS\Exceptions\AuthenticationException $e) {
    Response::redirect('/login?next=' . urlencode($request->getUri()))->send();

} catch (\Apex\CMS\Exceptions\ValidationException $e) {
    Response::json(['errors' => $e->getErrors()], 422)->send();

} catch (\Apex\CMS\Exceptions\NotFoundException $e) {
    http_response_code(404);
    if ($request->expectsJson()) {
        Response::json(['error' => 'Not Found', 'path' => $request->getUri()], 404)->send();
    } else {
        include __DIR__ . '/../templates/errors/404.php';
    }

} catch (\Throwable $e) {
    $code = $e->getCode() >= 400 ? (int)$e->getCode() : 500;
    error_log("[APEX CMS] {$e->getMessage()} in {$e->getFile()}:{$e->getLine()}");

    if ($request->expectsJson()) {
        $body = DEBUG
            ? ['error' => $e->getMessage(), 'trace' => $e->getTraceAsString()]
            : ['error' => 'Internal Server Error'];
        Response::json($body, 500)->send();
    } else {
        http_response_code(500);
        include __DIR__ . '/../templates/errors/500.php';
    }
}
