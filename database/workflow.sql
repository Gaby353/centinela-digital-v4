-- Tablas adicionales portables. No modifica ni elimina expedientes anteriores.
CREATE TABLE IF NOT EXISTS evaluaciones_caso (
 report_id VARCHAR(32) PRIMARY KEY REFERENCES reportes(id),
 answers TEXT NOT NULL,
 risk VARCHAR(20) NOT NULL,
 indicators TEXT NOT NULL,
 latitude DECIMAL(10,7),
 longitude DECIMAL(10,7),
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reglas_canalizacion (
 id VARCHAR(32) PRIMARY KEY,
 name VARCHAR(160) NOT NULL,
 case_type VARCHAR(80) NOT NULL,
 risk VARCHAR(20) NOT NULL,
 zone VARCHAR(120) NOT NULL,
 institution_id BIGINT NOT NULL,
 priority INTEGER NOT NULL,
 active SMALLINT NOT NULL DEFAULT 1,
 actor_id BIGINT NOT NULL,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS cierres_caso (
 id VARCHAR(32) PRIMARY KEY,
 report_id VARCHAR(32) NOT NULL REFERENCES reportes(id),
 result TEXT NOT NULL,
 lessons TEXT NOT NULL,
 actor_id BIGINT,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
