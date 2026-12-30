CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY,
    name TEXT NOT NULL,
    marks INTEGER[] NOT NULL,

    status TEXT DEFAULT 'pending' NOT NULL
        CHECK (
            status IN (
                'pending',
                'processing',
                'completed'
            )
        ),

    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);