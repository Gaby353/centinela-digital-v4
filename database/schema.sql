-- Esquema completo de Centinela Digital. No elimina datos existentes.

CREATE DATABASE IF NOT EXISTS centinela_digital_v4 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE centinela_digital_v4;

-- Cuentas y roles. password_hash guarda la huella de la contraseña. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `usuarios` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `name` varchar(120) NOT NULL,
  `email` varchar(254) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` enum('admin','atencion','consulta','ciudadano','moderador','especialista') NOT NULL DEFAULT 'ciudadano',
  `specialty` varchar(120) DEFAULT NULL,
  `active` tinyint(1) NOT NULL DEFAULT 1,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `last_login` datetime DEFAULT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice único: impide repetir esta combinación de valores.
  UNIQUE KEY `uq_users_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS recuperaciones_acceso (
  token_hash CHAR(64) PRIMARY KEY,
  user_id BIGINT UNSIGNED NOT NULL,
  expires_at BIGINT NOT NULL,
  CONSTRAINT fk_recovery_user FOREIGN KEY (user_id) REFERENCES usuarios(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Datos principales del caso. created_by es NULL para reportes anónimos. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `reportes` (
  `id` varchar(32) NOT NULL,
  `type` varchar(80) NOT NULL,
  `title` varchar(255) NOT NULL,
  `zone` varchar(120) NOT NULL,
  `location` varchar(300) DEFAULT NULL,
  `report_date` date NOT NULL,
  `risk` enum('Urgente','Alta','Media','Baja') NOT NULL DEFAULT 'Media',
  `status` enum('Nuevo','En proceso','Canalizado','Cerrado') NOT NULL DEFAULT 'Nuevo',
  `owner` varchar(160) NOT NULL DEFAULT 'Sin asignar',
  `specialist_id` bigint(20) unsigned DEFAULT NULL,
  `anonymous` tinyint(1) NOT NULL DEFAULT 1,
  `contact` varchar(300) DEFAULT NULL,
  `description` text NOT NULL,
  `route` varchar(500) DEFAULT NULL,
  `next_action` varchar(500) DEFAULT NULL,
  `due_date` date DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
  `updated_at` datetime NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  `created_by` bigint(20) unsigned DEFAULT NULL,
  `updated_by` bigint(20) unsigned DEFAULT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `idx_reports_status` (`status`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `idx_reports_risk` (`risk`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `idx_reports_date` (`report_date`),
  CONSTRAINT `fk_report_specialist` FOREIGN KEY (`specialist_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL,
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `fk_reports_created_by` (`created_by`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `fk_reports_updated_by` (`updated_by`),
-- Exige que exista el registro relacionado. SET NULL conserva la fila y borra solo la referencia a su padre eliminado.
  CONSTRAINT `fk_reports_created_by` FOREIGN KEY (`created_by`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL,
-- Exige que exista el registro relacionado. SET NULL conserva la fila y borra solo la referencia a su padre eliminado.
  CONSTRAINT `fk_reports_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Historial ordenado visible en el seguimiento. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `eventos_reporte` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `position_no` int(10) unsigned NOT NULL,
  `title` varchar(200) NOT NULL,
  `detail` text DEFAULT NULL,
  `event_time` varchar(100) DEFAULT NULL,
  `actor_id` bigint(20) unsigned DEFAULT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice único: impide repetir esta combinación de valores.
  UNIQUE KEY `uq_event_position` (`report_id`,`position_no`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `idx_events_actor` (`actor_id`),
-- Exige que exista el registro relacionado. SET NULL conserva la fila y borra solo la referencia a su padre eliminado.
  CONSTRAINT `fk_events_actor` FOREIGN KEY (`actor_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL,
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `fk_events_report` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Compatibilidad con el esquema anterior. Las cargas actuales usan archivos_privados. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `evidencias_reporte` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `filename` varchar(255) NOT NULL,
  `created_at` datetime NOT NULL DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `idx_evidence_report` (`report_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `fk_evidence_report` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Hash de la clave privada para consultar un reporte sin cuenta. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `claves_reporte` (
  `report_id` varchar(32) NOT NULL,
  `token_hash` char(64) NOT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`report_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `fk_clave_reporte` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Versión del aviso aceptado al crear el reporte. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `consentimientos` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `version` varchar(30) NOT NULL,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `report_id` (`report_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `consentimientos_ibfk_1` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Directorio público con teléfonos y fuentes oficiales. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `instituciones` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `name` varchar(160) NOT NULL,
  `phone` varchar(40) NOT NULL,
  `region` varchar(100) NOT NULL,
  `service` varchar(500) NOT NULL,
  `source_url` varchar(600) NOT NULL,
  `verified_at` date NOT NULL,
  `active` tinyint(4) NOT NULL DEFAULT 1,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Catálogo de información preventiva sobre violencia. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `contenidos` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `title` varchar(160) NOT NULL,
  `description` text NOT NULL,
  `source_url` varchar(600) NOT NULL,
  `active` tinyint(4) DEFAULT 1,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Formulario en progreso de una cuenta, almacenado como texto JSON. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `borradores` (
  `user_id` bigint(20) unsigned NOT NULL,
  `payload` mediumtext NOT NULL,
  `updated_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`user_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `borradores_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `usuarios` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Avisos para titulares de reportes identificados. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `notificaciones` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `user_id` bigint(20) unsigned NOT NULL,
  `report_id` varchar(32) DEFAULT NULL,
  `message` varchar(500) NOT NULL,
  `is_read` tinyint(4) DEFAULT 0,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `user_id` (`user_id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `report_id` (`report_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `notificaciones_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `usuarios` (`id`) ON DELETE CASCADE,
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `notificaciones_ibfk_2` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Comentarios internos exclusivos de administración. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `notas_caso` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `actor_id` bigint(20) unsigned NOT NULL,
  `detail` text NOT NULL,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `report_id` (`report_id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `actor_id` (`actor_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `notas_caso_ibfk_1` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE,
-- Exige que exista el registro relacionado.
  CONSTRAINT `notas_caso_ibfk_2` FOREIGN KEY (`actor_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Orientaciones registradas hacia instituciones, sin envío externo automático. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `canalizaciones` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `institution_id` bigint(20) unsigned NOT NULL,
  `actor_id` bigint(20) unsigned NOT NULL,
  `detail` varchar(500) NOT NULL,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `report_id` (`report_id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `institution_id` (`institution_id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `actor_id` (`actor_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `canalizaciones_ibfk_1` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE,
-- Exige que exista el registro relacionado.
  CONSTRAINT `canalizaciones_ibfk_2` FOREIGN KEY (`institution_id`) REFERENCES `instituciones` (`id`),
-- Exige que exista el registro relacionado.
  CONSTRAINT `canalizaciones_ibfk_3` FOREIGN KEY (`actor_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Acciones pendientes con fecha límite. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `tareas` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `title` varchar(300) NOT NULL,
  `due_date` date NOT NULL,
  `done` tinyint(4) DEFAULT 0,
  `actor_id` bigint(20) unsigned NOT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `report_id` (`report_id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `actor_id` (`actor_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `tareas_ibfk_1` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE,
-- Exige que exista el registro relacionado.
  CONSTRAINT `tareas_ibfk_2` FOREIGN KEY (`actor_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Valoración de atención de un reporte cerrado. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `encuestas` (
  `report_id` varchar(32) NOT NULL,
  `score` tinyint(3) unsigned NOT NULL,
  `comment` varchar(1000) DEFAULT NULL,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`report_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `encuestas_ibfk_1` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Peticiones de soporte, recuperación y datos personales. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `solicitudes` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `user_id` bigint(20) unsigned DEFAULT NULL,
  `kind` varchar(30) NOT NULL,
  `contact` varchar(254) NOT NULL,
  `message` text NOT NULL,
  `status` varchar(30) DEFAULT 'Pendiente',
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `user_id` (`user_id`),
-- Exige que exista el registro relacionado. SET NULL conserva la fila y borra solo la referencia a su padre eliminado.
  CONSTRAINT `solicitudes_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Registro de quién realizó cada acción administrativa. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `auditoria` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `actor_id` bigint(20) unsigned DEFAULT NULL,
  `action` varchar(100) NOT NULL,
  `target` varchar(80) NOT NULL,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `actor_id` (`actor_id`),
-- Exige que exista el registro relacionado. SET NULL conserva la fila y borra solo la referencia a su padre eliminado.
  CONSTRAINT `auditoria_ibfk_1` FOREIGN KEY (`actor_id`) REFERENCES `usuarios` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Metadatos de evidencias, cuyos bytes se guardan en una carpeta privada. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `archivos_privados` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `report_id` varchar(32) NOT NULL,
  `original_name` varchar(255) NOT NULL,
  `storage_name` varchar(80) NOT NULL,
  `mime` varchar(100) NOT NULL,
  `size_bytes` int(11) NOT NULL,
  `created_at` datetime DEFAULT current_timestamp(),
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `report_id` (`report_id`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `archivos_privados_ibfk_1` FOREIGN KEY (`report_id`) REFERENCES `reportes` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Contador de intentos de acceso por correo y ventana temporal. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `limites_acceso` (
  `bucket` char(64) NOT NULL,
  `attempts` int(11) NOT NULL,
  `window_start` bigint(20) NOT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`bucket`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Hashes y vencimiento de sesiones, para poder revocarlas en el servidor. IF NOT EXISTS conserva una tabla ya creada.
CREATE TABLE IF NOT EXISTS `sesiones` (
  `token_hash` char(64) NOT NULL,
  `user_id` bigint(20) unsigned NOT NULL,
  `expires_at` bigint(20) NOT NULL,
-- Clave primaria: identifica de forma única cada fila de esta tabla.
  PRIMARY KEY (`token_hash`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `user_id` (`user_id`),
-- Índice para agilizar búsquedas sobre esta columna, sin prohibir valores repetidos.
  KEY `idx_session_expiry` (`expires_at`),
-- Exige que exista el registro relacionado. CASCADE elimina el registro dependiente al borrar su padre.
  CONSTRAINT `sesiones_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `usuarios` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
