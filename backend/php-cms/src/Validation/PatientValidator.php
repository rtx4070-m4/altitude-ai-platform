<?php
declare(strict_types=1);
namespace Apex\CMS\Validation;

class PatientValidator {
    private array $data;
    private array $errors = [];

    public function __construct(array $data) { $this->data = $data; }

    public function passes(): bool {
        $this->errors = [];
        if (empty($this->data['date_of_birth'])) {
            $this->errors['date_of_birth'] = 'Date of birth is required';
        } elseif (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $this->data['date_of_birth'])) {
            $this->errors['date_of_birth'] = 'Date must be YYYY-MM-DD';
        }
        if (empty($this->data['gender'])) {
            $this->errors['gender'] = 'Gender is required';
        } elseif (!in_array($this->data['gender'], ['male','female','non_binary','prefer_not_to_say'])) {
            $this->errors['gender'] = 'Invalid gender value';
        }
        if (isset($this->data['altitude_m']) && ((float)$this->data['altitude_m'] < 0 || (float)$this->data['altitude_m'] > 9000)) {
            $this->errors['altitude_m'] = 'Altitude must be 0-9000m';
        }
        if (isset($this->data['country']) && strlen($this->data['country']) !== 2) {
            $this->errors['country'] = 'Country must be 2-letter ISO code';
        }
        return empty($this->errors);
    }

    public function errors(): array { return $this->errors; }

    public function validated(): array {
        return array_filter($this->data, fn($k) => in_array($k, [
            'study_id','date_of_birth','gender','ethnicity','altitude_m',
            'country','latitude','longitude','height_cm','weight_kg','smoking_status'
        ]), ARRAY_FILTER_USE_KEY);
    }
}
