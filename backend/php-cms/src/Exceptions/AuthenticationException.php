<?php
declare(strict_types=1);
namespace Apex\CMS\Exceptions;
class AuthenticationException extends \RuntimeException {
    public function __construct(string $msg = '') { parent::__construct($msg); }
}
