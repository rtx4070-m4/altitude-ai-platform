<?php
declare(strict_types=1);
namespace Apex\CMS\Middleware;
use Apex\CMS\Request;
use Apex\CMS\Exceptions\AuthenticationException;
class AuthMiddleware {
    public function handle(Request $req): void {
        $token = $_COOKIE['apex_token'] ?? ($_SERVER['HTTP_AUTHORIZATION'] ?? '');
        if (empty($token)) throw new AuthenticationException("Not authenticated");
    }
}
