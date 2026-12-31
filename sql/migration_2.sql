CREATE TABLE IF NOT EXISTS outbox (

    job_id UUID PRIMARY KEY
        REFERENCES jobs(id),

    payload JSONB NOT NULL,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT NOW(),

    sent_at TIMESTAMPTZ
);