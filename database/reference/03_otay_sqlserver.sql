-- Banco Municipal de Tijuana | Sucursal Otay, SQL Server
-- En SSMS, ejecutar el archivo completo en la instancia local de la práctica.
IF DB_ID(N'bt_otay') IS NULL
    CREATE DATABASE bt_otay;
GO
USE bt_otay;
GO
IF DB_NAME() <> N'bt_otay'
    THROW 51000, N'Seleccione la base bt_otay antes de ejecutar la instalación.', 1;

SET NOCOUNT ON;
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'dbo.replica_tipos_cuenta', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.replica_tipos_cuenta (
            id_tipo_cuenta INT PRIMARY KEY,
            nombre NVARCHAR(40) NOT NULL,
            activo BIT NOT NULL,
            version INT NOT NULL DEFAULT 1
        );
    END;

    IF OBJECT_ID(N'dbo.replica_tipos_movimiento', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.replica_tipos_movimiento (
            id_tipo_movimiento INT PRIMARY KEY,
            nombre NVARCHAR(40) NOT NULL,
            version INT NOT NULL DEFAULT 1
        );
    END;

    IF OBJECT_ID(N'dbo.replica_roles', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.replica_roles (
            id_rol INT PRIMARY KEY,
            nombre NVARCHAR(40) NOT NULL,
            version INT NOT NULL DEFAULT 1
        );
    END;

    IF OBJECT_ID(N'dbo.clientes_contacto', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.clientes_contacto (
            id_cliente_global UNIQUEIDENTIFIER PRIMARY KEY,
            telefono NVARCHAR(25),
            correo_contacto NVARCHAR(120),
            actualizado_en DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
        );
    END;

    IF OBJECT_ID(N'dbo.direcciones_clientes', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.direcciones_clientes (
            id_direccion UNIQUEIDENTIFIER PRIMARY KEY,
            id_cliente_global UNIQUEIDENTIFIER NOT NULL,
            calle NVARCHAR(100) NOT NULL,
            numero NVARCHAR(20),
            colonia NVARCHAR(100),
            codigo_postal NVARCHAR(10),
            principal BIT NOT NULL DEFAULT 0
        );
    END;

    IF OBJECT_ID(N'dbo.cuentas', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.cuentas (
            id_cuenta_global UNIQUEIDENTIFIER PRIMARY KEY,
            numero_cuenta NVARCHAR(20) NOT NULL UNIQUE,
            id_cliente_global UNIQUEIDENTIFIER NOT NULL,
            id_tipo_cuenta INT NOT NULL REFERENCES dbo.replica_tipos_cuenta(id_tipo_cuenta),
            id_sucursal INT NOT NULL DEFAULT 2 CHECK(id_sucursal=2),
            saldo DECIMAL(15,2) NOT NULL DEFAULT 0 CHECK(saldo>=0),
            fecha_apertura DATE NOT NULL,
            estatus NVARCHAR(20) NOT NULL DEFAULT 'ACTIVA' CHECK(estatus IN ('ACTIVA','BLOQUEADA','CANCELADA'))
        );
    END;

    IF OBJECT_ID(N'dbo.movimientos', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.movimientos (
            id_movimiento_global UNIQUEIDENTIFIER PRIMARY KEY,
            id_cuenta_global UNIQUEIDENTIFIER NOT NULL REFERENCES dbo.cuentas(id_cuenta_global),
            id_tipo_movimiento INT NOT NULL REFERENCES dbo.replica_tipos_movimiento(id_tipo_movimiento),
            monto DECIMAL(15,2) NOT NULL CHECK(monto>0),
            saldo_anterior DECIMAL(15,2),
            saldo_posterior DECIMAL(15,2),
            fecha_hora DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            referencia_operacion UNIQUEIDENTIFIER NOT NULL
        );
    END;

    IF OBJECT_ID(N'dbo.tarjetas', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.tarjetas (
            id_tarjeta_global UNIQUEIDENTIFIER PRIMARY KEY,
            id_cuenta_global UNIQUEIDENTIFIER NULL REFERENCES dbo.cuentas(id_cuenta_global),
            id_cliente_global UNIQUEIDENTIFIER NOT NULL,
            tipo NVARCHAR(20) NOT NULL CHECK(tipo IN ('DEBITO','CREDITO')),
            numero_enmascarado NVARCHAR(24) NOT NULL,
            fecha_vencimiento DATE,
            estatus NVARCHAR(20) NOT NULL DEFAULT 'ACTIVA' CHECK(estatus IN ('ACTIVA','BLOQUEADA','CANCELADA')),
            CHECK((tipo='DEBITO' AND id_cuenta_global IS NOT NULL) OR tipo='CREDITO')
        );
    END;

    IF OBJECT_ID(N'dbo.creditos_tarjeta', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.creditos_tarjeta (
            id_credito_global UNIQUEIDENTIFIER PRIMARY KEY,
            id_tarjeta_global UNIQUEIDENTIFIER NOT NULL UNIQUE REFERENCES dbo.tarjetas(id_tarjeta_global),
            limite_credito DECIMAL(15,2) NOT NULL CHECK(limite_credito>0),
            saldo_utilizado DECIMAL(15,2) NOT NULL DEFAULT 0,
            fecha_corte DATE,
            estado NVARCHAR(20) NOT NULL DEFAULT 'ACTIVO' CHECK(estado IN ('ACTIVO','BLOQUEADO','CANCELADO')),
            CONSTRAINT CK_creditos_tarjeta_saldo_utilizado
                CHECK (saldo_utilizado >= 0 AND saldo_utilizado <= limite_credito)
        );
    END;

    IF OBJECT_ID(N'dbo.pagos_tarjeta_credito', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.pagos_tarjeta_credito (
            id_pago_global UNIQUEIDENTIFIER PRIMARY KEY,
            id_credito_global UNIQUEIDENTIFIER NOT NULL REFERENCES dbo.creditos_tarjeta(id_credito_global),
            id_cuenta_origen_global UNIQUEIDENTIFIER,
            monto DECIMAL(15,2) NOT NULL CHECK(monto>0),
            fecha_hora DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            estado NVARCHAR(20) NOT NULL CHECK(estado IN ('PENDIENTE','APLICADO','FALLIDO'))
        );
    END;

    IF OBJECT_ID(N'dbo.empleados', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.empleados (
            id_empleado_global UNIQUEIDENTIFIER PRIMARY KEY,
            nombre NVARCHAR(100) NOT NULL,
            apellido_paterno NVARCHAR(70),
            puesto NVARCHAR(60) NOT NULL,
            correo NVARCHAR(120),
            id_sucursal INT NOT NULL DEFAULT 2 CHECK(id_sucursal=2),
            activo BIT NOT NULL DEFAULT 1
        );
    END;

    IF OBJECT_ID(N'dbo.auditoria_local', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.auditoria_local (
            id_evento_global UNIQUEIDENTIFIER PRIMARY KEY,
            id_usuario UNIQUEIDENTIFIER,
            accion NVARCHAR(100) NOT NULL,
            entidad NVARCHAR(60),
            fecha_hora DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            enviado_central BIT NOT NULL DEFAULT 0
        );
    END;

    IF OBJECT_ID(N'dbo.operaciones_distribuidas', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.operaciones_distribuidas (
            id_operacion_global UNIQUEIDENTIFIER PRIMARY KEY,
            clase NVARCHAR(40) NOT NULL CHECK(clase IN ('TRANSFERENCIA','PAGO')),
            estado_local NVARCHAR(25) NOT NULL CHECK(estado_local IN ('RESERVADA','APLICADA','COMPENSADA')),
            monto DECIMAL(15,2) NOT NULL CHECK(monto>0),
            ultima_actualizacion DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
        );
    END;

    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE object_id = OBJECT_ID(N'dbo.movimientos') AND name = N'idx_mov_cuenta_fecha'
    )
        CREATE INDEX idx_mov_cuenta_fecha ON dbo.movimientos (id_cuenta_global, fecha_hora);

    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE object_id = OBJECT_ID(N'dbo.cuentas') AND name = N'idx_cuentas_cliente'
    )
        CREATE INDEX idx_cuentas_cliente ON dbo.cuentas (id_cliente_global);

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

-- Cuenta únicamente las tablas que forman parte de este script.
SELECT DB_NAME() AS base_de_datos, COUNT(*) AS tablas_de_otay
FROM sys.tables
WHERE schema_id = SCHEMA_ID(N'dbo')
  AND name IN (
      N'replica_tipos_cuenta', N'replica_tipos_movimiento', N'replica_roles',
      N'clientes_contacto', N'direcciones_clientes', N'cuentas',
      N'movimientos', N'tarjetas', N'creditos_tarjeta',
      N'pagos_tarjeta_credito', N'empleados', N'auditoria_local',
      N'operaciones_distribuidas'
  );

SELECT name AS regla, definition AS condicion
FROM sys.check_constraints
WHERE parent_object_id = OBJECT_ID(N'dbo.creditos_tarjeta')
  AND parent_column_id = 0;
