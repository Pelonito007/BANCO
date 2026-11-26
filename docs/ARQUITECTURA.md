# Arquitectura BMT — versión final (dos equipos)

**Banco Central (ID 1):** Mac con Flask/MySQL, directorio maestro de clientes,
cuentas, accesos, saldos y operaciones centrales. El administrador supervisa
ambas sedes. Las cuentas de Central tienen su libro propio en `central_cuentas`
y se operan con `app/services/central_local.py`.

**Otay (ID 2):** Windows con Flask/SQL Server Express; su API protegida con
un token servidor-servidor confirma aperturas, saldos, movimientos, estados y
emisiones de tarjeta. MySQL guarda directorio y réplicas autorizadas de Otay,
no reemplaza al libro mayor remoto.

La distribución combina **fragmentación horizontal** por sucursal,
**fragmentación vertical** de datos sensibles y **replicación** de datos de
consulta y movimientos de Otay. Se controlan roles ADMINISTRADOR, GERENTE,
CAJERO, CLIENTE y alcance por sucursal en las rutas Flask.

**Inconsistencia eventual:** no hay transacción ACID conjunta entre MySQL y
SQL Server; la API remota se confirma primero y el directorio MySQL después.
Ante cortes de comunicación se exige verificar y conciliar, sin inventar
retrocesos de operaciones monetarias.

Las transferencias siguen las reglas implementadas en
`app/services/transferencias.py`. Para el flujo de estados y pruebas, consulta
`docs/CAMBIOS_FINALES_2026_11_26.md`.
