<?php
declare(strict_types=1);
namespace Apex\CMS\Controllers;
use Apex\CMS\{Request, Response};
class AuthController {
    public function showLogin(Request $req): Response { return Response::json(['page' => 'login']); }
    public function login(Request $req): Response {
        $data = $req->all();
        if (empty($data['email']) || empty($data['password'])) return Response::json(['error' => 'Missing credentials'], 400);
        return Response::json(['token' => 'demo_token', 'message' => 'Authenticate via API gateway']);
    }
    public function logout(Request $req): Response { return Response::redirect('/'); }
}
