<?php
declare(strict_types=1);
namespace Apex\CMS\Controllers;
use Apex\CMS\{Request, Response};
class LabController {
    public function index(Request $req): Response { return Response::json(['labs' => []]); }
    public function importCsv(Request $req): Response { return Response::json(['imported' => 0]); }
    public function show(Request $req, string $id): Response { return Response::json(['id' => $id]); }
}
