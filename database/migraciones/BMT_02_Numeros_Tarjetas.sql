-- Banco Municipal de Tijuana: numeración ficticia de tarjetas.
-- Ejecutar una vez en MySQL Workbench. No modifica ni elimina tablas existentes.
USE bancotijuanacentral;
CREATE TABLE IF NOT EXISTS central_numeros_tarjeta (
    id_tarjeta_global CHAR(36) COLLATE utf8mb4_unicode_ci NOT NULL,
    numero_tarjeta CHAR(16) COLLATE utf8mb4_unicode_ci NOT NULL,
    fecha_asignacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_tarjeta_global),
    UNIQUE KEY uk_bmt_numero_tarjeta (numero_tarjeta)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
