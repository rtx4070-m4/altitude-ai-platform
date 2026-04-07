<?php
/**
 * APEX CMS — Patient Controller
 * Handles clinical data ingestion, CRF management, and CSV import.
 */

declare(strict_types=1);

namespace Apex\CMS\Controllers;

use Apex\CMS\{Request, Response, View};
use Apex\CMS\Database\Connection;
use Apex\CMS\Validation\PatientValidator;
use Apex\CMS\Services\{AuditService, NotificationService};
use PDO;
use Ramsey\Uuid\Uuid;

class PatientController
{
    private PDO $db;
    private AuditService $audit;

    public function __construct()
    {
        $this->db    = Connection::getInstance();
        $this->audit = new AuditService($this->db);
    }

    // ─── List Patients ───────────────────────────────────────────

    public function index(Request $request): Response
    {
        $page     = max(1, (int)($request->query('page', '1')));
        $limit    = min(100, max(10, (int)($request->query('limit', '20'))));
        $offset   = ($page - 1) * $limit;
        $search   = $request->query('q', '');
        $country  = $request->query('country', '');
        $riskMin  = $request->query('min_altitude', '');

        // Build query
        $conditions = ['p.is_active = TRUE'];
        $params     = [];

        if ($search !== '') {
            $conditions[] = "(p.study_id ILIKE :search OR p.ethnicity ILIKE :search)";
            $params[':search'] = "%{$search}%";
        }
        if ($country !== '') {
            $conditions[] = "p.country = :country";
            $params[':country'] = strtoupper($country);
        }
        if ($riskMin !== '') {
            $conditions[] = "p.altitude_m >= :alt_min";
            $params[':alt_min'] = (float)$riskMin;
        }

        $where = 'WHERE ' . implode(' AND ', $conditions);

        // Count
        $countStmt = $this->db->prepare("SELECT COUNT(*) FROM patients p {$where}");
        $countStmt->execute($params);
        $total = (int)$countStmt->fetchColumn();

        // Fetch
        $stmt = $this->db->prepare("
            SELECT
                p.id, p.study_id, p.date_of_birth, p.gender, p.ethnicity,
                p.altitude_m, p.country, p.created_at,
                pr.latest_ams_risk,
                pr.latest_risk_level,
                pr.avg_spo2,
                pr.vital_count
            FROM patients p
            LEFT JOIN patient_risk_summary pr ON pr.patient_id = p.id
            {$where}
            ORDER BY p.created_at DESC
            LIMIT :limit OFFSET :offset
        ");
        $stmt->execute(array_merge($params, [':limit' => $limit, ':offset' => $offset]));
        $patients = $stmt->fetchAll(PDO::FETCH_ASSOC);

        if ($request->expectsJson()) {
            return Response::json([
                'data' => $patients,
                'meta' => [
                    'total'   => $total,
                    'page'    => $page,
                    'limit'   => $limit,
                    'pages'   => (int)ceil($total / $limit),
                ],
            ]);
        }

        return View::render('patients/index', compact('patients', 'total', 'page', 'limit', 'search', 'country'));
    }

    // ─── Show Patient ────────────────────────────────────────────

    public function show(Request $request, string $id): Response
    {
        $patient = $this->findPatientOrFail($id);
        $vitals  = $this->getRecentVitals($patient['id'], 10);
        $labs    = $this->getRecentLabs($patient['id'], 5);
        $diagnoses = $this->getDiagnoses($patient['id']);

        if ($request->expectsJson()) {
            return Response::json(compact('patient', 'vitals', 'labs', 'diagnoses'));
        }

        return View::render('patients/show', compact('patient', 'vitals', 'labs', 'diagnoses'));
    }

    // ─── Create Form ─────────────────────────────────────────────

    public function create(Request $request): Response
    {
        return View::render('patients/create', [
            'countries' => $this->getCountryList(),
            'errors'    => [],
            'old'       => [],
        ]);
    }

    // ─── Store New Patient ────────────────────────────────────────

    public function store(Request $request): Response
    {
        $data = $request->all();
        $validator = new PatientValidator($data);

        if (!$validator->passes()) {
            if ($request->expectsJson()) {
                return Response::json(['errors' => $validator->errors()], 422);
            }
            return View::render('patients/create', [
                'errors'    => $validator->errors(),
                'old'       => $data,
                'countries' => $this->getCountryList(),
            ]);
        }

        $validated = $validator->validated();
        $id        = Uuid::uuid4()->toString();
        $studyId   = $this->generateStudyId();

        $stmt = $this->db->prepare("
            INSERT INTO patients (
                id, study_id, date_of_birth, gender, ethnicity,
                altitude_m, country, latitude, longitude, created_by
            ) VALUES (
                :id, :study_id, :dob, :gender, :ethnicity,
                :altitude, :country, :lat, :lon, :created_by
            )
        ");

        $stmt->execute([
            ':id'         => $id,
            ':study_id'   => $studyId,
            ':dob'        => $validated['date_of_birth'],
            ':gender'     => $validated['gender'],
            ':ethnicity'  => $validated['ethnicity'] ?? null,
            ':altitude'   => $validated['altitude_m'] ?? null,
            ':country'    => $validated['country'] ?? null,
            ':lat'        => $validated['latitude'] ?? null,
            ':lon'        => $validated['longitude'] ?? null,
            ':created_by' => $request->user()->id ?? null,
        ]);

        // Also insert demographics if provided
        if (!empty($validated['height_cm']) || !empty($validated['weight_kg'])) {
            $dStmt = $this->db->prepare("
                INSERT INTO patient_demographics (patient_id, height_cm, weight_kg, smoking_status)
                VALUES (:pid, :h, :w, :s)
            ");
            $dStmt->execute([
                ':pid' => $id,
                ':h'   => $validated['height_cm']   ?? null,
                ':w'   => $validated['weight_kg']   ?? null,
                ':s'   => $validated['smoking_status'] ?? 'never',
            ]);
        }

        $this->audit->log('create', 'patient', $id, null, $validated, $request);

        if ($request->expectsJson()) {
            return Response::json(['id' => $id, 'study_id' => $studyId, 'message' => 'Patient created'], 201);
        }

        return Response::redirect("/cms/patients/{$id}")->withFlash('success', "Patient {$studyId} created.");
    }

    // ─── CSV Batch Import ─────────────────────────────────────────

    public function apiImport(Request $request): Response
    {
        $file = $request->file('csv');
        if (!$file || $file['error'] !== UPLOAD_ERR_OK) {
            return Response::json(['error' => 'CSV file required'], 400);
        }

        $maxSize = 10 * 1024 * 1024; // 10MB
        if ($file['size'] > $maxSize) {
            return Response::json(['error' => 'CSV file too large (max 10MB)'], 413);
        }

        // Validate MIME
        $finfo = new \finfo(FILEINFO_MIME_TYPE);
        $mime  = $finfo->file($file['tmp_name']);
        if (!in_array($mime, ['text/plain', 'text/csv', 'application/csv', 'application/octet-stream'])) {
            return Response::json(['error' => "Invalid file type: {$mime}"], 400);
        }

        $handle  = fopen($file['tmp_name'], 'r');
        $headers = array_map('strtolower', array_map('trim', fgetcsv($handle)));

        $required = ['date_of_birth', 'gender', 'altitude_m'];
        $missing  = array_diff($required, $headers);
        if (!empty($missing)) {
            fclose($handle);
            return Response::json(['error' => 'Missing required columns: ' . implode(', ', $missing)], 422);
        }

        $imported = 0;
        $errors   = [];
        $row      = 1;

        $this->db->beginTransaction();
        try {
            while (($data = fgetcsv($handle)) !== false) {
                $row++;
                $record = array_combine($headers, $data);

                $validator = new PatientValidator($record);
                if (!$validator->passes()) {
                    $errors[] = ['row' => $row, 'errors' => $validator->errors()];
                    continue;
                }

                $v = $validator->validated();
                $id = Uuid::uuid4()->toString();
                $studyId = $this->generateStudyId();

                $stmt = $this->db->prepare("
                    INSERT INTO patients (id, study_id, date_of_birth, gender, altitude_m, country)
                    VALUES (:id, :sid, :dob, :gender, :alt, :country)
                    ON CONFLICT (study_id) DO NOTHING
                ");
                $stmt->execute([
                    ':id'      => $id,
                    ':sid'     => $v['study_id'] ?? $studyId,
                    ':dob'     => $v['date_of_birth'],
                    ':gender'  => $v['gender'],
                    ':alt'     => $v['altitude_m'] ?? null,
                    ':country' => $v['country'] ?? null,
                ]);

                $imported++;
            }

            $this->db->commit();
        } catch (\Throwable $e) {
            $this->db->rollBack();
            fclose($handle);
            return Response::json(['error' => 'Import failed: ' . $e->getMessage()], 500);
        }

        fclose($handle);

        return Response::json([
            'imported' => $imported,
            'errors'   => count($errors),
            'error_details' => array_slice($errors, 0, 20),
            'message'  => "Successfully imported {$imported} patients.",
        ]);
    }

    // ─── Helper Methods ──────────────────────────────────────────

    private function findPatientOrFail(string $id): array
    {
        $stmt = $this->db->prepare("SELECT * FROM patients WHERE id = :id AND is_active = TRUE");
        $stmt->execute([':id' => $id]);
        $patient = $stmt->fetch(PDO::FETCH_ASSOC);

        if (!$patient) {
            throw new \Apex\CMS\Exceptions\NotFoundException("Patient {$id} not found");
        }
        return $patient;
    }

    private function getRecentVitals(string $patientId, int $limit): array
    {
        $stmt = $this->db->prepare("
            SELECT * FROM vital_signs
            WHERE patient_id = :pid
            ORDER BY recorded_at DESC LIMIT :lim
        ");
        $stmt->execute([':pid' => $patientId, ':lim' => $limit]);
        return $stmt->fetchAll(PDO::FETCH_ASSOC);
    }

    private function getRecentLabs(string $patientId, int $limit): array
    {
        $stmt = $this->db->prepare("
            SELECT * FROM lab_results
            WHERE patient_id = :pid
            ORDER BY resulted_at DESC LIMIT :lim
        ");
        $stmt->execute([':pid' => $patientId, ':lim' => $limit]);
        return $stmt->fetchAll(PDO::FETCH_ASSOC);
    }

    private function getDiagnoses(string $patientId): array
    {
        $stmt = $this->db->prepare("
            SELECT * FROM diagnoses WHERE patient_id = :pid ORDER BY diagnosed_at DESC
        ");
        $stmt->execute([':pid' => $patientId]);
        return $stmt->fetchAll(PDO::FETCH_ASSOC);
    }

    private function generateStudyId(): string
    {
        $stmt = $this->db->query("SELECT COUNT(*) FROM patients");
        $count = (int)$stmt->fetchColumn();
        return 'APX-' . str_pad((string)($count + 1001), 4, '0', STR_PAD_LEFT);
    }

    private function getCountryList(): array
    {
        return [
            'NP' => 'Nepal', 'CN' => 'China', 'IN' => 'India',
            'BO' => 'Bolivia', 'PE' => 'Peru', 'PK' => 'Pakistan',
            'TZ' => 'Tanzania', 'ET' => 'Ethiopia', 'US' => 'United States',
        ];
    }

    public function update(Request $request, string $id): Response
    {
        $this->findPatientOrFail($id);
        $data = $request->all();

        $allowed = ['gender', 'ethnicity', 'altitude_m', 'country', 'latitude', 'longitude'];
        $updates = array_intersect_key($data, array_flip($allowed));

        if (empty($updates)) {
            return Response::json(['error' => 'No valid fields to update'], 400);
        }

        $sets   = implode(', ', array_map(fn($k) => "{$k} = :{$k}", array_keys($updates)));
        $params = [':id' => $id];
        foreach ($updates as $k => $v) { $params[":{$k}"] = $v; }

        $stmt = $this->db->prepare("UPDATE patients SET {$sets}, updated_at = NOW() WHERE id = :id");
        $stmt->execute($params);

        $this->audit->log('update', 'patient', $id, null, $updates, $request);
        return Response::json(['message' => 'Updated', 'id' => $id]);
    }

    public function destroy(Request $request, string $id): Response
    {
        $this->findPatientOrFail($id);
        $stmt = $this->db->prepare("UPDATE patients SET is_active = FALSE WHERE id = :id");
        $stmt->execute([':id' => $id]);
        $this->audit->log('delete', 'patient', $id, null, null, $request);
        return Response::redirect('/cms/patients')->withFlash('success', 'Patient deactivated.');
    }

    public function edit(Request $request, string $id): Response
    {
        $patient = $this->findPatientOrFail($id);
        return View::render('patients/edit', ['patient' => $patient, 'countries' => $this->getCountryList()]);
    }

    public function apiShow(Request $request, string $id): Response
    {
        $patient = $this->findPatientOrFail($id);
        return Response::json($patient);
    }
}
