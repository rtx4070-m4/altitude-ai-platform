<?php
declare(strict_types=1);
namespace Apex\CMS\Controllers;
use Apex\CMS\{Request, Response};
class VitalsController {
    public function showUpload(Request $req): Response { return Response::json(['page' => 'vitals_upload']); }
    public function processUpload(Request $req): Response { return Response::json(['imported' => 0]); }
    public function showManual(Request $req): Response { return Response::json(['page' => 'vitals_manual']); }
    public function storeManual(Request $req): Response { return Response::json(['saved' => true]); }
    public function apiBatchImport(Request $req): Response { return Response::json(['imported' => 0]); }
}
