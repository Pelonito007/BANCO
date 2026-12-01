-- Ejecutar como administrador de MySQL. No modifica la base bancaria.
CREATE DATABASE IF NOT EXISTS bmt_espejo_otay CHARACTER SET utf8mb4;
CREATE TABLE IF NOT EXISTS bmt_espejo_otay.instantanea (
 origen INT PRIMARY KEY,
 capturado VARCHAR(40) NOT NULL,
 sha256 CHAR(64) NOT NULL,
 contenido LONGTEXT NOT NULL,
 recibido TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 CHECK (origen=2)
) ENGINE=InnoDB;
