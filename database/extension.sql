-- UDMSS additions (safe to run on every start)
ALTER TABLE users DROP CONSTRAINT IF EXISTS users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check
    CHECK (role IN ('patient','doctor','nurse','pharmacist','admin','lab','registration'));

CREATE TABLE IF NOT EXISTS lab_requests (
    request_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id  int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    test_type  varchar(60) NOT NULL CHECK (btrim(test_type) <> ''),
    priority   varchar(10) NOT NULL DEFAULT 'routine' CHECK (priority IN ('routine','urgent')),
    status     varchar(10) NOT NULL DEFAULT 'requested'
               CHECK (status IN ('requested','collected','completed','cancelled')),
    lab_id     int REFERENCES lab_results(lab_id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS nursing_notes (
    note_id    int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    nurse_id   int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    note_text  text NOT NULL CHECK (btrim(note_text) <> ''),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS referrals (
    referral_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    patient_id  int NOT NULL REFERENCES patients(patient_id) ON DELETE CASCADE,
    doctor_id   int NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    specialty   varchar(60) NOT NULL,
    reason      text NOT NULL CHECK (btrim(reason) <> ''),
    priority    varchar(10) NOT NULL DEFAULT 'routine' CHECK (priority IN ('routine','urgent')),
    created_at  timestamptz NOT NULL DEFAULT now()
);
