-- MAGHES Remote Self-Service Verification (Pilot: Cilacap & Sukoharjo)
-- Jalankan sekali pada Supabase SQL Editor (database publik maghes-public-db).
-- Arsitektur Outbound-Only: Server intranet 10.4.2.6 tidak membuka port ke internet.

-- 1. Katalog daftar tabel target terbaru dari PostGIS intranet (disinkronkan worker)
CREATE TABLE IF NOT EXISTS public.maghes_table_catalog (
    schema_name text NOT NULL CHECK (schema_name ~ '^[a-z]+_[0-9]{4}$'),
    table_name text NOT NULL,
    layer_type text NOT NULL DEFAULT 'unknown',
    row_count bigint NOT NULL DEFAULT 0,
    last_verified_at timestamptz,
    last_verified_by text,
    synced_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (schema_name, table_name)
);

CREATE INDEX IF NOT EXISTS maghes_table_catalog_schema_idx
    ON public.maghes_table_catalog (schema_name, table_name DESC);

-- 2. Antrean perintah verifikasi mandiri (Remote Trigger -> Intranet Compute)
CREATE TABLE IF NOT EXISTS public.maghes_qa_jobs (
    id uuid PRIMARY KEY,
    schema_name text NOT NULL CHECK (schema_name ~ '^[a-z]+_[0-9]{4}$'),
    table_name text NOT NULL,
    layer_type text NOT NULL DEFAULT 'unknown',
    lane text NOT NULL DEFAULT 'fast' CHECK (lane IN ('fast', 'heavy')),
    requested_by text NOT NULL,
    status text NOT NULL DEFAULT 'QUEUED'
        CHECK (status IN ('QUEUED', 'RUNNING', 'DONE', 'FAILED', 'CANCELLED')),
    progress_pct integer NOT NULL DEFAULT 0 CHECK (progress_pct BETWEEN 0 AND 100),
    stage_msg text NOT NULL DEFAULT 'Menunggu antrean engine intranet...',
    published_id bigint,
    score_overall numeric(5,1),
    total_record bigint,
    error_msg text,
    worker_id text,
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    finished_at timestamptz,
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- Cegah duplikat antrean untuk tabel yang sama saat masih QUEUED / RUNNING
CREATE UNIQUE INDEX IF NOT EXISTS maghes_one_active_qa_job_per_table
    ON public.maghes_qa_jobs (schema_name, table_name)
    WHERE status IN ('QUEUED', 'RUNNING');

CREATE INDEX IF NOT EXISTS maghes_qa_jobs_queue_idx
    ON public.maghes_qa_jobs (status, lane, created_at ASC);

CREATE INDEX IF NOT EXISTS maghes_qa_jobs_recent_idx
    ON public.maghes_qa_jobs (schema_name, created_at DESC);

-- 3. Heartbeat status hidup engine intranet 10.4.2.6
CREATE TABLE IF NOT EXISTS public.maghes_worker_heartbeat (
    worker_id text PRIMARY KEY,
    host_label text NOT NULL DEFAULT '10.4.2.6',
    pilot_schemas text NOT NULL DEFAULT 'cilacap_5221,sukoharjo_5223',
    active_jobs integer NOT NULL DEFAULT 0,
    status text NOT NULL DEFAULT 'ONLINE',
    last_seen_at timestamptz NOT NULL DEFAULT now()
);
