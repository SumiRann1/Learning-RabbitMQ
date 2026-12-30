BEGIN;

ALTER TABLE jobs
DROP CONSTRAINT IF EXISTS jobs_status_check;

ALTER TABLE jobs
ADD CONSTRAINT jobs_status_check
CHECK (
    status IN (
        'pending',
        'processing',
        'completed',
        'failed'
    )
);

ALTER TABLE jobs
ADD COLUMN IF NOT EXISTS attempts INTEGER DEFAULT 0 NOT NULL;

ALTER TABLE jobs
ADD COLUMN IF NOT EXISTS last_error TEXT;

COMMIT;