CREATE TABLE IF NOT EXISTS memberships (
    subject text NOT NULL,
    tenant uuid NOT NULL,
    active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (subject, tenant)
);
CREATE TABLE IF NOT EXISTS items (
    id uuid PRIMARY KEY,
    tenant uuid NOT NULL,
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 100)
);
CREATE INDEX IF NOT EXISTS items_tenant_id ON items (tenant, id);
