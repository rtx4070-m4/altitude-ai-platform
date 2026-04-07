<?php
declare(strict_types=1);
namespace Apex\CMS\Exceptions;
class ValidationException extends \RuntimeException {
    private array $errs;
    public function __construct(string $msg = '', array $errs = []) {
        parent::__construct($msg);
        $this->errs = $errs;
    }
    public function getErrors(): array { return $this->errs; }
}
