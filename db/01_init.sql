-- ONLY synthetic demonstration records. No actual employee records or real secrets.
CREATE TABLE employee_leave (
    employee_id TEXT PRIMARY KEY CHECK (employee_id ~ '^E[0-9]{3}$'),
    annual_entitlement INTEGER NOT NULL CHECK (annual_entitlement >= 0),
    annual_used INTEGER NOT NULL CHECK (annual_used BETWEEN 0 AND annual_entitlement),
    sick_entitlement INTEGER NOT NULL CHECK (sick_entitlement >= 0),
    sick_used INTEGER NOT NULL CHECK (sick_used BETWEEN 0 AND sick_entitlement),
    balance_as_of DATE NOT NULL
);
INSERT INTO employee_leave VALUES
('E102', 24, 12, 8, 2, '2026-12-20'),
('E103', 24, 7, 8, 1, '2026-12-20');

CREATE TABLE tickets (
    ticket_id UUID PRIMARY KEY,
    employee_id TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('HR', 'IT')),
    summary TEXT NOT NULL CHECK (char_length(summary) BETWEEN 3 AND 500),
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Narrow DB permissions. MCP cannot change balances or read/write tickets.
CREATE ROLE mcp_reader LOGIN PASSWORD 'reader-local-demo';
CREATE ROLE ticket_writer LOGIN PASSWORD 'writer-local-demo';
REVOKE ALL ON employee_leave FROM PUBLIC;
REVOKE ALL ON tickets FROM PUBLIC;
GRANT SELECT (employee_id, annual_entitlement, annual_used, sick_entitlement, sick_used, balance_as_of)
ON employee_leave TO mcp_reader;
GRANT INSERT ON tickets TO ticket_writer;
