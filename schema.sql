CREATE TABLE vendors (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    vendor_id INTEGER REFERENCES vendors(id),
    file_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    document_type TEXT CHECK (document_type IN ('invoice', 'receipt')),
    invoice_number TEXT,
    document_date DATE,
    currency TEXT CHECK (currency IN ('NGN', 'USD', 'GBP', 'EUR')),
    subtotal NUMERIC(14,2),
    tax NUMERIC(14,2),
    total NUMERIC(14,2),
    category TEXT,
    status TEXT NOT NULL DEFAULT 'uploaded'
        CHECK (status IN ('uploaded', 'needs_review', 'approved')),
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE line_items (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    description TEXT,
    quantity NUMERIC(12,3),
    unit_price NUMERIC(14,2),
    amount NUMERIC(14,2)
);

CREATE TABLE flags (
    id SERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    flag_type TEXT NOT NULL,
    message TEXT NOT NULL
);
