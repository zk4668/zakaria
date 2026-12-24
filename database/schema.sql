-- ============================================================================
-- Hakeem Healthcare System - complete PostgreSQL database (schema + sample data)
-- Target: PostgreSQL 13+. Create an empty database first (CREATE DATABASE hakeem;),
-- connect to it, then run this whole file (psql -f, pgAdmin, or VS Code PostgreSQL extension).
-- ============================================================================

-- Optional: uncomment to wipe an existing Hakeem database before re-running this file.
-- DROP VIEW IF EXISTS v_low_stock, v_active_prescriptions, v_upcoming_appointments, v_patient_summary;
-- DROP TABLE IF EXISTS inventory_movements, audit_chain_head, audit_log, interaction_rules, notifications,
--     messages, prescriptions, inventory, appointments, visit_notes, vitals, lab_results, conditions,
--     allergies, patients, users CASCADE;
-- DROP FUNCTION IF EXISTS log_inventory_movement(), patient_risk_score(int), verify_audit_chain(),
--     audit_before_insert(), audit_immutable(), audit_row_hash(text,int,text,text,text,timestamptz), assert_user_role();

-- ============================================================================
-- Hakeem Project - PostgreSQL schema (corrected version of H_P_schema.sql)
-- Target: PostgreSQL 13+
-- ============================================================================

-- ----------------------------------------------------------------------------
-- users: every account (patient, doctor, nurse, pharmacist, admin)
-- ----------------------------------------------------------------------------
CREATE TABLE users (
    user_id        int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login_id       varchar(20)  NOT NULL UNIQUE,
    password_hash  text         NOT NULL,
    full_name      varchar(100) NOT NULL,
    role           varchar(20)  NOT NULL
                   CHECK (role IN ('patient','doctor','nurse','pharmacist','admin')),
    specialty      varchar(60),
    status         varchar(20)  NOT NULL DEFAULT 'active'
                   CHECK (status IN ('active','inactive','suspended')),
    failed_logins  smallint     NOT NULL DEFAULT 0,
    locked_until   timestamptz,
    created_at     timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT doctor_has_specialty CHECK (role <> 'doctor' OR specialty IS NOT NULL),
    CONSTRAINT only_doctor_specialty CHECK (role = 'doctor' OR specialty IS NULL)
);

-- ----------------------------------------------------------------------------
-- patients: FK now points patients.user_id -> users.user_id (was reversed)
-- ----------------------------------------------------------------------------
CREATE TABLE patients (
    patient_id          int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id             int UNIQUE REFERENCES users(user_id) ON DELETE RESTRICT,
    national_number     char(10)     NOT NULL UNIQUE CHECK (national_number ~ '^[0-9]{10}$'),
    full_name           varchar(100) NOT NULL,
    date_of_birth       date         NOT NULL CHECK (date_of_birth <= CURRENT_DATE),
    sex                 varchar(10)  NOT NULL CHECK (sex IN ('male','female')),
    phone               varchar(20)  CHECK (phone ~ '^\+?[0-9]{8,15}$'),
    risk_score          smallint     NOT NULL DEFAULT 0 CHECK (risk_score BETWEEN 0 AND 100),
    primary_doctor_id   int REFERENCES users(user_id) ON DELETE RESTRICT,
    insurance_provider  varchar(80),
    policy_no           varchar(30),
    insurance_status    varchar(20)  NOT NULL DEFAULT 'none'
                        CHECK (insurance_status IN ('active','expired','none')),
    care_plan           text,
    created_at          timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT active_insurance_has_policy
        CHECK (insurance_status <> 'active'
               OR (insurance_provider IS NOT NULL AND policy_no IS NOT NULL))
);

CREATE TABLE allergies (
    allergy_id  int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id  int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    substance   varchar(80) NOT NULL CHECK (btrim(substance) <> '')
);
CREATE UNIQUE INDEX allergies_unique ON allergies (patient_id, lower(btrim(substance)));

CREATE TABLE conditions (
    condition_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id   int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    name         varchar(80) NOT NULL CHECK (btrim(name) <> '')
);
CREATE UNIQUE INDEX conditions_unique ON conditions (patient_id, lower(btrim(name)));

CREATE TABLE lab_results (
    lab_id       int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id   int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    ordered_by   int REFERENCES users(user_id) ON DELETE RESTRICT,
    lab_type     varchar(60) NOT NULL,
    value        varchar(40) NOT NULL,
    value_num    numeric,
    ref_range    varchar(60),
    flag         varchar(10) NOT NULL DEFAULT 'normal'
                 CHECK (flag IN ('normal','low','high','critical')),
    result_date  date NOT NULL DEFAULT CURRENT_DATE
);
CREATE INDEX lab_results_patient_idx ON lab_results (patient_id, result_date DESC);

CREATE TABLE vitals (
    vital_id        int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id      int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    recorded_by     int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    recorded_at     timestamptz NOT NULL DEFAULT now(),
    blood_pressure  varchar(7) CHECK (blood_pressure ~ '^[0-9]{2,3}/[0-9]{2,3}$'),
    heart_rate      smallint CHECK (heart_rate BETWEEN 20 AND 250),
    temp_c          decimal(3,1) CHECK (temp_c BETWEEN 30.0 AND 45.0),
    spo2            smallint CHECK (spo2 BETWEEN 50 AND 100),
    flag            varchar(10) NOT NULL DEFAULT 'normal'
                    CHECK (flag IN ('normal','abnormal','critical')),
    CONSTRAINT vitals_not_empty CHECK (
        blood_pressure IS NOT NULL OR heart_rate IS NOT NULL
        OR temp_c IS NOT NULL OR spo2 IS NOT NULL)
);
CREATE INDEX vitals_patient_idx ON vitals (patient_id, recorded_at DESC);

CREATE TABLE visit_notes (
    note_id     int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id  int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id   int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    visit_date  date NOT NULL,
    note_text   text NOT NULL CHECK (btrim(note_text) <> '')
);
CREATE INDEX visit_notes_patient_idx ON visit_notes (patient_id, visit_date DESC);

CREATE TABLE appointments (
    appointment_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id     int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id      int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    appt_date      date NOT NULL,
    appt_time      time NOT NULL,
    specialty      varchar(60) NOT NULL,
    status         varchar(15) NOT NULL DEFAULT 'scheduled'
                   CHECK (status IN ('scheduled','completed','cancelled','no_show')),
    reason         varchar(200),
    reminder_sent  boolean NOT NULL DEFAULT false,
    created_at     timestamptz NOT NULL DEFAULT now()
);
-- A slot is only blocked while the appointment is still scheduled/completed.
CREATE UNIQUE INDEX appointments_doctor_slot
    ON appointments (doctor_id, appt_date, appt_time)
    WHERE status IN ('scheduled','completed');
CREATE UNIQUE INDEX appointments_patient_slot
    ON appointments (patient_id, appt_date, appt_time)
    WHERE status IN ('scheduled','completed');
CREATE INDEX appointments_patient_idx ON appointments (patient_id, appt_date);

-- ----------------------------------------------------------------------------
-- inventory comes before prescriptions so prescriptions can reference it
-- ----------------------------------------------------------------------------
CREATE TABLE inventory (
    inventory_id       int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    drug_name          varchar(80) NOT NULL UNIQUE,
    stock              int NOT NULL DEFAULT 0 CHECK (stock >= 0),
    reorder_threshold  int NOT NULL DEFAULT 0 CHECK (reorder_threshold >= 0),
    unit               varchar(20) NOT NULL,
    generic_name       varchar(80),     -- e.g. 'Amoxicillin'; used by allergy / interaction screening
    drug_class         varchar(60)      -- e.g. 'Penicillin', 'NSAID'
);
CREATE UNIQUE INDEX inventory_drug_lower ON inventory (lower(btrim(drug_name)));

CREATE TABLE prescriptions (
    rx_id              int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id         int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id          int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    inventory_id       int NOT NULL REFERENCES inventory(inventory_id) ON DELETE RESTRICT,
    medication         varchar(80) NOT NULL,
    dosage             varchar(80) NOT NULL,
    quantity           int NOT NULL DEFAULT 1 CHECK (quantity > 0),
    status             varchar(15) NOT NULL DEFAULT 'active'
                       CHECK (status IN ('active','dispensed','cancelled','expired')),
    issued_on          date NOT NULL DEFAULT CURRENT_DATE,
    expires_on         date NOT NULL,
    is_chronic         boolean NOT NULL DEFAULT false,
    refill_days        smallint NOT NULL DEFAULT 30 CHECK (refill_days > 0),
    next_renewal       date,
    last_dispensed_on  date,
    dispensed_by       int REFERENCES users(user_id) ON DELETE RESTRICT,
    pharmacy           varchar(80),
    override_reason    text,
    CONSTRAINT rx_dates CHECK (expires_on >= issued_on),
    CONSTRAINT rx_renewal_after_issue CHECK (next_renewal IS NULL OR next_renewal >= issued_on),
    CONSTRAINT chronic_has_renewal CHECK (NOT is_chronic OR status <> 'active'
                                          OR last_dispensed_on IS NULL OR next_renewal IS NOT NULL)
);
CREATE INDEX prescriptions_patient_idx ON prescriptions (patient_id, status);
CREATE INDEX prescriptions_renewal_idx ON prescriptions (next_renewal) WHERE status = 'active';

CREATE TABLE messages (
    message_id    int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    from_user_id  int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    to_user_id    int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    body          text NOT NULL CHECK (char_length(btrim(body)) BETWEEN 1 AND 2000),
    sent_at       timestamptz NOT NULL DEFAULT now(),
    read_at       timestamptz,
    CONSTRAINT no_self_message CHECK (from_user_id <> to_user_id)
);
CREATE INDEX messages_to_idx   ON messages (to_user_id, sent_at DESC);
CREATE INDEX messages_from_idx ON messages (from_user_id, sent_at DESC);

CREATE TABLE notifications (
    notification_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         int NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    type            varchar(20) NOT NULL
                    CHECK (type IN ('appointment','prescription','lab','vitals',
                                    'message','inventory','refill','system')),
    text            varchar(255) NOT NULL,
    is_read         boolean NOT NULL DEFAULT false,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX notifications_user_idx ON notifications (user_id, is_read, created_at DESC);

CREATE TABLE interaction_rules (
    rule_id      int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    substance_a  varchar(80) NOT NULL,
    substance_b  varchar(80) NOT NULL,
    severity     varchar(20) NOT NULL
                 CHECK (severity IN ('minor','moderate','major','contraindicated')),
    note         text,
    CONSTRAINT distinct_substances CHECK (lower(btrim(substance_a)) <> lower(btrim(substance_b)))
);
-- (A,B) and (B,A) are the same rule
CREATE UNIQUE INDEX interaction_pair_unique ON interaction_rules (
    least(lower(btrim(substance_a)), lower(btrim(substance_b))),
    greatest(lower(btrim(substance_a)), lower(btrim(substance_b))));

-- ----------------------------------------------------------------------------
-- audit_log: tamper-evident SHA-256 hash chain maintained by the database
-- ----------------------------------------------------------------------------
CREATE TABLE audit_log (
    audit_id   int PRIMARY KEY,                 -- assigned by trigger (gap-free)
    user_id    int REFERENCES users(user_id) ON DELETE RESTRICT,
    role       varchar(20),
    action     varchar(60)  NOT NULL,
    resource   varchar(120) NOT NULL,
    logged_at  timestamptz  NOT NULL DEFAULT clock_timestamp(),
    prev_hash  char(64)     NOT NULL,
    hash       char(64)     NOT NULL UNIQUE
);
CREATE INDEX audit_log_user_idx ON audit_log (user_id, logged_at DESC);

CREATE TABLE audit_chain_head (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    seq       int  NOT NULL,
    hash      char(64) NOT NULL
);
INSERT INTO audit_chain_head (seq, hash) VALUES (0, repeat('0', 64));

CREATE FUNCTION audit_row_hash(p_prev text, p_user int, p_role text, p_action text,
                               p_resource text, p_at timestamptz)
RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT encode(sha256(convert_to(concat_ws('|', p_prev, p_user, p_role, p_action, p_resource,
             to_char(p_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US')), 'UTF8')), 'hex')
$$;

CREATE FUNCTION audit_before_insert() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE h audit_chain_head%ROWTYPE;
BEGIN
    SELECT * INTO h FROM audit_chain_head FOR UPDATE;      -- serialises writers
    NEW.audit_id  := h.seq + 1;
    NEW.logged_at := clock_timestamp();
    NEW.prev_hash := h.hash;
    NEW.hash      := audit_row_hash(h.hash, NEW.user_id, NEW.role, NEW.action,
                                    NEW.resource, NEW.logged_at);
    UPDATE audit_chain_head SET seq = NEW.audit_id, hash = NEW.hash;
    RETURN NEW;
END $$;
CREATE TRIGGER audit_chain BEFORE INSERT ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_before_insert();

CREATE FUNCTION audit_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only' USING ERRCODE = 'insufficient_privilege';
END $$;
CREATE TRIGGER audit_no_change BEFORE UPDATE OR DELETE ON audit_log
    FOR EACH ROW EXECUTE FUNCTION audit_immutable();
CREATE TRIGGER audit_no_truncate BEFORE TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_immutable();

-- Returns NULL when the chain is intact, otherwise the first broken audit_id.
CREATE FUNCTION verify_audit_chain() RETURNS int LANGUAGE plpgsql AS $$
DECLARE r audit_log%ROWTYPE; expected text := repeat('0', 64); h audit_chain_head%ROWTYPE; n int := 0;
BEGIN
    FOR r IN SELECT * FROM audit_log ORDER BY audit_id LOOP
        n := n + 1;
        IF r.audit_id <> n OR r.prev_hash <> expected
           OR r.hash <> audit_row_hash(r.prev_hash, r.user_id, r.role, r.action, r.resource, r.logged_at)
        THEN RETURN r.audit_id; END IF;
        expected := r.hash;
    END LOOP;
    SELECT * INTO h FROM audit_chain_head;
    IF h.seq <> n OR h.hash <> expected THEN RETURN n + 1; END IF;   -- tail was cut off
    RETURN NULL;
END $$;

-- ----------------------------------------------------------------------------
-- Role integrity: a doctor column must reference a doctor, etc.
-- ----------------------------------------------------------------------------
CREATE FUNCTION assert_user_role() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE uid int; r text;
BEGIN
    uid := (to_jsonb(NEW) ->> TG_ARGV[0])::int;
    IF uid IS NULL THEN RETURN NEW; END IF;
    SELECT role INTO r FROM users WHERE user_id = uid;
    IF r IS NULL OR NOT (r = ANY (string_to_array(TG_ARGV[1], ','))) THEN
        RAISE EXCEPTION '%.% must reference a user with role in (%)', TG_TABLE_NAME, TG_ARGV[0], TG_ARGV[1]
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER chk_patient_user   BEFORE INSERT OR UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('user_id', 'patient');
CREATE TRIGGER chk_primary_doctor BEFORE INSERT OR UPDATE ON patients
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('primary_doctor_id', 'doctor');
CREATE TRIGGER chk_appt_doctor    BEFORE INSERT OR UPDATE ON appointments
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('doctor_id', 'doctor');
CREATE TRIGGER chk_rx_doctor      BEFORE INSERT OR UPDATE ON prescriptions
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('doctor_id', 'doctor');
CREATE TRIGGER chk_rx_pharmacist  BEFORE INSERT OR UPDATE ON prescriptions
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('dispensed_by', 'pharmacist');
CREATE TRIGGER chk_note_doctor    BEFORE INSERT OR UPDATE ON visit_notes
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('doctor_id', 'doctor');
CREATE TRIGGER chk_vitals_by      BEFORE INSERT OR UPDATE ON vitals
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('recorded_by', 'nurse,doctor');
CREATE TRIGGER chk_lab_by         BEFORE INSERT OR UPDATE ON lab_results
    FOR EACH ROW EXECUTE FUNCTION assert_user_role('ordered_by', 'doctor');

-- ----------------------------------------------------------------------------
-- Stock movement history: every change of inventory.stock is recorded automatically
-- ----------------------------------------------------------------------------
CREATE TABLE inventory_movements (
    movement_id   int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inventory_id  int NOT NULL REFERENCES inventory(inventory_id) ON DELETE CASCADE,
    delta         int NOT NULL CHECK (delta <> 0),
    stock_after   int NOT NULL CHECK (stock_after >= 0),
    moved_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX inventory_movements_idx ON inventory_movements (inventory_id, moved_at DESC);

CREATE FUNCTION log_inventory_movement() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.stock IS DISTINCT FROM COALESCE(OLD.stock, 0) THEN
        INSERT INTO inventory_movements (inventory_id, delta, stock_after)
        VALUES (NEW.inventory_id, NEW.stock - COALESCE(OLD.stock, 0), NEW.stock);
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER inventory_stock_log AFTER INSERT OR UPDATE OF stock ON inventory
    FOR EACH ROW EXECUTE FUNCTION log_inventory_movement();

-- ----------------------------------------------------------------------------
-- Risk score (0-100). Same rules as the application (risk section of hakeem.py).
-- ----------------------------------------------------------------------------
CREATE FUNCTION patient_risk_score(p_id int) RETURNS int LANGUAGE sql STABLE AS $$
    SELECT LEAST(100,
        COALESCE((SELECT CASE WHEN a >= 75 THEN 25 WHEN a >= 65 THEN 20 WHEN a >= 50 THEN 10
                              WHEN a >= 35 THEN 5 ELSE 0 END
                    FROM (SELECT date_part('year', age(CURRENT_DATE, date_of_birth))::int AS a
                            FROM patients WHERE patient_id = p_id) x), 0)
      + LEAST(25, 5  * (SELECT count(*) FROM conditions WHERE patient_id = p_id))
      + LEAST(15, 3  * (SELECT count(*) FROM prescriptions
                         WHERE patient_id = p_id AND is_chronic AND status = 'active'))
      + LEAST(20, 10 * (SELECT count(*) FROM vitals WHERE patient_id = p_id AND flag = 'critical'
                         AND recorded_at > now() - interval '90 days'))
      + LEAST(9,  3  * (SELECT count(*) FROM vitals WHERE patient_id = p_id AND flag = 'abnormal'
                         AND recorded_at > now() - interval '90 days'))
      + LEAST(15, 5  * (SELECT count(*) FROM lab_results WHERE patient_id = p_id AND flag = 'critical'
                         AND result_date > CURRENT_DATE - 90))
      + LEAST(6,  2  * (SELECT count(*) FROM lab_results WHERE patient_id = p_id AND flag IN ('low','high')
                         AND result_date > CURRENT_DATE - 90))
    )::int
$$;

-- ----------------------------------------------------------------------------
-- Reporting views
-- ----------------------------------------------------------------------------
CREATE VIEW v_patient_summary AS
SELECT p.patient_id, p.full_name, p.sex,
       date_part('year', age(CURRENT_DATE, p.date_of_birth))::int AS age,
       p.risk_score,
       CASE WHEN p.risk_score < 30 THEN 'low' WHEN p.risk_score < 60 THEN 'medium' ELSE 'high' END AS risk_level,
       d.full_name AS primary_doctor, p.insurance_status,
       (SELECT count(*) FROM prescriptions r WHERE r.patient_id = p.patient_id AND r.status = 'active') AS active_prescriptions,
       (SELECT string_agg(a.substance, ', ' ORDER BY a.substance) FROM allergies a WHERE a.patient_id = p.patient_id) AS allergies,
       (SELECT string_agg(c.name, ', ' ORDER BY c.name) FROM conditions c WHERE c.patient_id = p.patient_id) AS conditions
FROM patients p LEFT JOIN users d ON d.user_id = p.primary_doctor_id;

CREATE VIEW v_upcoming_appointments AS
SELECT a.appointment_id, a.appt_date, a.appt_time, a.specialty, a.reason,
       p.patient_id, p.full_name AS patient, d.user_id AS doctor_id, d.full_name AS doctor
FROM appointments a
JOIN patients p ON p.patient_id = a.patient_id
JOIN users d ON d.user_id = a.doctor_id
WHERE a.status = 'scheduled' AND a.appt_date >= CURRENT_DATE
ORDER BY a.appt_date, a.appt_time;

CREATE VIEW v_active_prescriptions AS
SELECT r.rx_id, p.patient_id, p.full_name AS patient, r.medication, r.dosage, r.quantity, r.is_chronic,
       d.full_name AS doctor, r.issued_on, r.expires_on, (r.expires_on - CURRENT_DATE) AS days_left,
       r.next_renewal, (r.next_renewal IS NOT NULL AND r.next_renewal <= CURRENT_DATE + 7) AS refill_due_soon
FROM prescriptions r
JOIN patients p ON p.patient_id = r.patient_id
JOIN users d ON d.user_id = r.doctor_id
WHERE r.status = 'active' AND r.expires_on >= CURRENT_DATE;

CREATE VIEW v_low_stock AS
SELECT inventory_id, drug_name, stock, reorder_threshold, unit, (reorder_threshold - stock) AS shortfall
FROM inventory WHERE stock <= reorder_threshold ORDER BY shortfall DESC;


-- ============================================================================
-- Hakeem Project - sample data (development / demo only)
-- Run after the schema. Logins and passwords:
--   admin  / Admin@Hakeem26      doc1, doc2 / Doctor@Hakeem26
--   nurse1 / Nurse@Hakeem26      pharm1     / Pharm@Hakeem26
--   pat1, pat2, pat3 / Patient@Hakeem26
-- Change or delete these accounts before any real use.
-- ============================================================================
BEGIN;

-- 1. Users: 1 admin, 2-3 doctors, 4 nurse, 5 pharmacist, 6-8 patients
INSERT INTO users (login_id, password_hash, full_name, role, specialty) VALUES
('admin',  'scrypt$16384$8$1$+2PHlqBxZP6kmmeyDlRxRw==$ut07PYX8iORjkw5qkVSDp5JGPDXkduslvYENXXzFiZE=', 'مدير النظام - أحمد الخطيب', 'admin',      NULL),
('doc1',   'scrypt$16384$8$1$lYqjPZhanW3ykWY4R9D83g==$Vv17/rYvf9/HxwzuRW/w9R0HhW1Z44Ai+mnIzE1yn0I=',   'د. سامر الحديدي',           'doctor',     'طب باطني'),
('doc2',   'scrypt$16384$8$1$lYqjPZhanW3ykWY4R9D83g==$Vv17/rYvf9/HxwzuRW/w9R0HhW1Z44Ai+mnIzE1yn0I=',   'د. ليلى المجالي',           'doctor',     'أمراض القلب'),
('nurse1', 'scrypt$16384$8$1$jBejev/U04PFumdXisHIXA==$fSeH+YLv1/rmjWZqTfEONLQJGQTwDFgf58RbpDdeGmY=', 'ممرضة سارة العتوم',         'nurse',      NULL),
('pharm1', 'scrypt$16384$8$1$HCWcAfEOYzzgsDODWiGeRQ==$HOoLL31WYLZZZbIdpDLucmr6fGIGCDce2edKxq4Ys2A=', 'صيدلي طارق الزعبي',         'pharmacist', NULL),
('pat1',   'scrypt$16384$8$1$kEXXES4H7DdiqOuha7GYaw==$RTG1OfvJMSYJwJPIEYptrNIV3uuSXL9EEvzTN2GZB9U=',   'محمد عبدالله الرواشدة',     'patient',    NULL),
('pat2',   'scrypt$16384$8$1$kEXXES4H7DdiqOuha7GYaw==$RTG1OfvJMSYJwJPIEYptrNIV3uuSXL9EEvzTN2GZB9U=',   'فاطمة محمود الطراونة',      'patient',    NULL),
('pat3',   'scrypt$16384$8$1$kEXXES4H7DdiqOuha7GYaw==$RTG1OfvJMSYJwJPIEYptrNIV3uuSXL9EEvzTN2GZB9U=',   'خالد يوسف البشير',          'patient',    NULL);

-- 2. Patients (hypertension -> cardiology; diabetes and check-ups -> internal medicine)
INSERT INTO patients (user_id, national_number, full_name, date_of_birth, sex, phone, primary_doctor_id,
                      insurance_provider, policy_no, insurance_status, care_plan) VALUES
(6, '9901045123', 'محمد عبدالله الرواشدة', '1990-05-14', 'male',   '+962791234567', 3,
    'التأمين الصحي المدني', 'INS-2026-1001', 'active', 'متابعة ضغط الدم والالتزام بالحمية قليلة الصوديوم'),
(7, '9852019876', 'فاطمة محمود الطراونة',  '1985-11-22', 'female', '+962789876543', 2,
    'شركة الشرق العربي للتأمين', 'INS-2026-2045', 'active', 'متابعة السكري التراكمي وفحص وظائف الكلى كل 3 أشهر'),
(8, '2001103344', 'خالد يوسف البشير',      '2001-03-08', 'male',   '+962775544332', 2,
    NULL, NULL, 'none', 'فحص دوري سنوي عام');

-- 3. Allergies and conditions
INSERT INTO allergies (patient_id, substance) VALUES (1, 'Penicillin'), (2, 'Sulfa');
INSERT INTO conditions (patient_id, name) VALUES
(1, 'Hypertension'), (2, 'Type 2 Diabetes'), (2, 'Dyslipidemia');

-- 4. Inventory (generic_name / drug_class drive allergy and interaction screening)
INSERT INTO inventory (drug_name, stock, reorder_threshold, unit, generic_name, drug_class) VALUES
('Amlodipine 5mg',     120, 20, 'tablet',  'Amlodipine',    'Calcium channel blocker'),
('Metformin 850mg',    200, 30, 'tablet',  'Metformin',     'Biguanide'),
('Atorvastatin 20mg',   90, 15, 'tablet',  'Atorvastatin',  'Statin'),
('Amoxicillin 500mg',   60, 15, 'capsule', 'Amoxicillin',   'Penicillin'),
('Paracetamol 500mg',  300, 50, 'tablet',  'Paracetamol',   'Analgesic'),
('Warfarin 5mg',        40, 10, 'tablet',  'Warfarin',      'Anticoagulant'),
('Aspirin 100mg',      150, 25, 'tablet',  'Aspirin',       'NSAID'),
('Ibuprofen 400mg',     80, 20, 'tablet',  'Ibuprofen',     'NSAID');

-- 5. Interaction rules (substances may be a generic name or a drug class)
INSERT INTO interaction_rules (substance_a, substance_b, severity, note) VALUES
('Warfarin',   'NSAID',        'major',    'زيادة خطر النزيف الهضمي والعام عند الجمع بينهما'),
('Warfarin',   'Amoxicillin',  'moderate', 'قد يرفع المضاد الحيوي قيمة INR ويزيد فعالية الوارفارين'),
('Amlodipine', 'Atorvastatin', 'minor',    'تداخل طفيف يرفع تركيز الأتورفاستاتين بنسبة بسيطة');

-- 6. Vitals, labs and visit notes (flags follow the application's classification rules)
INSERT INTO vitals (patient_id, recorded_by, blood_pressure, heart_rate, temp_c, spo2, flag) VALUES
(1, 4, '142/91', 78, 36.8, 98, 'abnormal'),
(2, 4, '145/92', 84, 37.0, 97, 'abnormal'),
(3, 4, '118/76', 72, 36.6, 99, 'normal');

INSERT INTO lab_results (patient_id, ordered_by, lab_type, value, value_num, ref_range, flag) VALUES
(1, 3, 'Lipid Profile (LDL)', '115',  115,  '<130',      'normal'),
(2, 2, 'HbA1c',               '7.8',  7.8,  '<5.7',      'high'),
(3, 2, 'CBC Hemoglobin',      '15.1', 15.1, '13.5-17.5', 'normal');

INSERT INTO visit_notes (patient_id, doctor_id, visit_date, note_text) VALUES
(1, 3, CURRENT_DATE - 7, 'المريض يشكو من صداع خفيف صباحاً؛ تم تعديل جرعة أملوديبين والمتابعة بعد أسبوعين.'),
(2, 2, CURRENT_DATE - 3, 'نتيجة التراكمي مرتفعة نسبياً، تم التأكيد على الالتزام بالميتفورمين والنظام الغذائي.');

-- 7. Appointments on the next two working days (the clinic is closed Friday and Saturday)
WITH days AS (
    SELECT d::date AS d, row_number() OVER (ORDER BY d) AS n
    FROM generate_series(CURRENT_DATE + 2, CURRENT_DATE + 9, interval '1 day') AS g(d)
    WHERE extract(dow FROM d) NOT IN (5, 6)
)
INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, specialty, reason)
SELECT v.patient_id, v.doctor_id, days.d, v.t, u.specialty, v.reason
FROM (VALUES
    (1, 3, 1, TIME '10:00', 'متابعة قراءات ضغط الدم'),
    (2, 2, 2, TIME '11:30', 'مراجعة نتائج التحاليل الدورية')
) AS v(patient_id, doctor_id, n, t, reason)
JOIN days ON days.n = v.n
JOIN users u ON u.user_id = v.doctor_id;

-- 8. Prescriptions (chronic, valid 180 days)
INSERT INTO prescriptions (patient_id, doctor_id, inventory_id, medication, dosage, quantity,
                           issued_on, expires_on, is_chronic, refill_days) VALUES
(1, 3, 1, 'Amlodipine 5mg',    'حبة واحدة صباحاً بعد الإفطار', 30, CURRENT_DATE, CURRENT_DATE + 180, true, 30),
(2, 2, 2, 'Metformin 850mg',   'حبة مرتين يومياً مع الوجبات',  60, CURRENT_DATE, CURRENT_DATE + 180, true, 30),
(2, 2, 3, 'Atorvastatin 20mg', 'حبة واحدة مساءً',               30, CURRENT_DATE, CURRENT_DATE + 180, true, 30);

-- 9. Messages and notifications
INSERT INTO messages (from_user_id, to_user_id, body, read_at) VALUES
(6, 3, 'مرحباً دكتورة ليلى، قمت بقياس الضغط اليوم وكان 135/85، هل أستمر على نفس الجرعة؟', now()),
(3, 6, 'أهلاً محمد، نعم استمر على نفس الجرعة وسنراجع القراءات في موعدنا القادم.', NULL);

INSERT INTO notifications (user_id, type, text) VALUES
(6, 'appointment', 'لديك موعد قادم في عيادة أمراض القلب الساعة 10:00 صباحاً'),
(6, 'message',     'رسالة جديدة من د. ليلى المجالي'),
(7, 'lab',         'ظهرت نتيجة فحص HbA1c الخاصة بك، يرجى مراجعة الطبيب');

-- 10. Risk scores computed from the records above, then the first audit entry (starts the hash chain)
UPDATE patients SET risk_score = patient_risk_score(patient_id);

INSERT INTO audit_log (user_id, role, action, resource) VALUES (1, 'admin', 'SEED_DATABASE', 'system/init');

COMMIT;
