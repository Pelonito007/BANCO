-- Solo en sucursal Otay SQL Server. Semillas idempotentes.
USE bt_otay;
GO
IF NOT EXISTS(SELECT 1 FROM replica_tipos_cuenta WHERE id_tipo_cuenta=1)
INSERT INTO replica_tipos_cuenta VALUES (1,'AHORRO',1,1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_cuenta WHERE id_tipo_cuenta=2)
INSERT INTO replica_tipos_cuenta VALUES (2,'DEBITO',1,1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_cuenta WHERE id_tipo_cuenta=3)
INSERT INTO replica_tipos_cuenta VALUES (3,'NOMINA',1,1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_movimiento WHERE id_tipo_movimiento=1)
INSERT INTO replica_tipos_movimiento VALUES (1,'DEPOSITO',1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_movimiento WHERE id_tipo_movimiento=2)
INSERT INTO replica_tipos_movimiento VALUES (2,'RETIRO',1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_movimiento WHERE id_tipo_movimiento=3)
INSERT INTO replica_tipos_movimiento VALUES (3,'TRANSFERENCIA_SALIDA',1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_movimiento WHERE id_tipo_movimiento=4)
INSERT INTO replica_tipos_movimiento VALUES (4,'TRANSFERENCIA_ENTRADA',1);
IF NOT EXISTS(SELECT 1 FROM replica_tipos_movimiento WHERE id_tipo_movimiento=5)
INSERT INTO replica_tipos_movimiento VALUES (5,'PAGO_TARJETA_CREDITO',1);
IF NOT EXISTS(SELECT 1 FROM replica_roles WHERE id_rol=1)
INSERT INTO replica_roles VALUES (1,'ADMINISTRADOR',1);
IF NOT EXISTS(SELECT 1 FROM replica_roles WHERE id_rol=2)
INSERT INTO replica_roles VALUES (2,'GERENTE',1);
IF NOT EXISTS(SELECT 1 FROM replica_roles WHERE id_rol=3)
INSERT INTO replica_roles VALUES (3,'CAJERO',1);
IF NOT EXISTS(SELECT 1 FROM replica_roles WHERE id_rol=4)
INSERT INTO replica_roles VALUES (4,'CLIENTE',1);
GO
-- Antes de habilitar movimientos, verificar que referencia_operacion no tenga duplicados;
-- crear luego un indice UNIQUE, siguiendo 04_indices_idempotencia.txt.
