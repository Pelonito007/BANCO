-- Ejecutar como administrador en SSMS. No modifica bt_otay.
IF DB_ID(N'bmt_espejo_central') IS NULL CREATE DATABASE bmt_espejo_central;
GO
USE bmt_espejo_central;
GO
IF OBJECT_ID(N'dbo.instantanea',N'U') IS NULL
CREATE TABLE dbo.instantanea (
 origen INT PRIMARY KEY CHECK(origen=1),
 capturado VARCHAR(40) NOT NULL,
 sha256 CHAR(64) NOT NULL,
 contenido NVARCHAR(MAX) NOT NULL,
 recibido DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO
