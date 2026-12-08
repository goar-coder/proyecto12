-- Esquema de la base de conocimiento de EventHub (proyecto11).
-- Adaptado de RESUMEN_TECNICO_PROYECTO9.md sin multitenant: solo hay una empresa,
-- así que no hay empresa_id ni RLS. Se mantiene el rol de aplicación sin privilegios.
-- Idempotente: se puede volver a ejecutar como superusuario postgres.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS fragmentos (
    id          BIGSERIAL PRIMARY KEY,
    contenido   TEXT NOT NULL,
    embedding   vector(1536) NOT NULL,
    -- {"documento": <stem>, "archivo": <nombre.md>, "tipo": politica|faq|recinto|festival,
    --  "titulo": <título del documento>, "chunk": i, "total_chunks": n}
    metadata    JSONB NOT NULL DEFAULT '{}',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_fragmentos_embedding_hnsw
    ON fragmentos USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);
CREATE INDEX IF NOT EXISTS idx_fragmentos_documento ON fragmentos ((metadata->>'documento'));
CREATE INDEX IF NOT EXISTS idx_fragmentos_tipo ON fragmentos ((metadata->>'tipo'));

-- Búsqueda por similitud coseno (similitud = 1 - distancia).
-- SECURITY INVOKER: se ejecuta con los permisos de quien llama (rag_app).
CREATE OR REPLACE FUNCTION buscar_fragmentos_similares(
    query_embedding vector(1536),
    match_count     INT DEFAULT 4
)
RETURNS TABLE (id BIGINT, contenido TEXT, metadata JSONB, similitud FLOAT)
LANGUAGE sql STABLE SECURITY INVOKER
AS $$
    SELECT f.id, f.contenido, f.metadata, 1 - (f.embedding <=> query_embedding) AS similitud
    FROM fragmentos f
    ORDER BY f.embedding <=> query_embedding
    LIMIT match_count;
$$;

-- Rol de la aplicación: sin superusuario y con permisos mínimos (sin UPDATE).
-- Contraseña solo para el entorno local de Docker.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rag_app') THEN
        CREATE ROLE rag_app LOGIN PASSWORD 'rag_app_pass' NOSUPERUSER NOCREATEDB NOCREATEROLE;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO rag_app;
GRANT SELECT, INSERT, DELETE ON fragmentos TO rag_app;
GRANT USAGE ON SEQUENCE fragmentos_id_seq TO rag_app;
GRANT EXECUTE ON FUNCTION buscar_fragmentos_similares(vector, INT) TO rag_app;
