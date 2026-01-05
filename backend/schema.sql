-- PostgreSQL schema for tenants and strategies (Railway-compatible)
-- Run: psql "$DATABASE_URL" -f backend/schema.sql

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS tenants (
    id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slug             TEXT NOT NULL UNIQUE,
    name             TEXT NOT NULL,
    ventrata_api_key TEXT NOT NULL,
    trengo_token     TEXT NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS strategies (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code         TEXT NOT NULL UNIQUE, -- e.g., "xmas_eve"
    name         TEXT NOT NULL,
    tenant_id    UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    trengo_flow  TEXT NOT NULL,
    days_offset  INTEGER NOT NULL DEFAULT 1,
    mapper_name  TEXT NOT NULL,        -- corresponds to a function name in backend.tasks
    filters      JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_strategies_active ON strategies (is_active);
CREATE INDEX IF NOT EXISTS idx_strategies_tenant ON strategies (tenant_id);

-- Example seed data (remove or adjust for production)
-- INSERT INTO tenants (slug, name, ventrata_api_key, trengo_token)
-- VALUES ('mrt', 'Manchester River Tours', 'VENTRATA_KEY', 'TRENGO_TOKEN')
-- ON CONFLICT (slug) DO NOTHING;
--
-- INSERT INTO strategies (code, name, tenant_id, trengo_flow, days_offset, mapper_name, filters)
-- SELECT 'xmas_eve', 'Father Christmas - Day Before', t.id,
--        'ZCn3IaEKKOugp36erucP1voAlX3US8Pa', 1, 'map_xmas_cruise',
--        '{"product_name": "Cruise with Father Christmas", "status": "CONFIRMED"}'::jsonb
-- FROM tenants t WHERE t.slug = 'mrt'
-- ON CONFLICT (code) DO NOTHING;
