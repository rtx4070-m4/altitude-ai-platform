-- APEX: Load synthetic data from generated CSV files
-- Run after: python database/seeds/generate_synthetic_data.py
\COPY patients(id, study_id, date_of_birth, gender, ethnicity, altitude_m, latitude, longitude, country) FROM 'database/seeds/generated/patients.csv' CSV HEADER;
\COPY vital_signs(id, patient_id, recorded_at, source, systolic_bp, diastolic_bp, heart_rate, spo2, respiratory_rate, temperature, ams_score, rmssd) FROM 'database/seeds/generated/vitals.csv' CSV HEADER;
\COPY lab_results(id, patient_id, panel_name, test_name, result_value, unit, reference_low, reference_high, loinc_code, resulted_at) FROM 'database/seeds/generated/labs.csv' CSV HEADER;
\COPY diagnoses(id, patient_id, icd10_code, icd10_desc, diagnosis_type, diagnosed_at, confidence) FROM 'database/seeds/generated/diagnoses.csv' CSV HEADER;
\COPY medications(id, patient_id, generic_name, dose_value, dose_unit, frequency, route, start_date) FROM 'database/seeds/generated/medications.csv' CSV HEADER;
REFRESH MATERIALIZED VIEW patient_risk_summary;
