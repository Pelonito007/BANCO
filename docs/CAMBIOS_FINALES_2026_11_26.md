# Cambios finales · 26 de noviembre de 2026

## 1. Flujo de estados

| Acción en Estado | Banco Central MySQL | Otay SQL Server | Reglas |
|---|---|---|---|
| Activar | `ACTIVA` | `ACTIVA` confirmada | Cuenta Otay debe existir o confirmar alta remota |
| Pendiente | `PENDIENTE` | `BLOQUEADA` | Impide nuevos movimientos remotos |
| Cancelar | `CANCELADA` | `CANCELADA` | Solo con saldo cero y sin crédito utilizado |

SQL Server Otay ya instalado tiene una restricción CHECK que **no permite
`PENDIENTE`**, pero **sí permite `BLOQUEADA`**. Por eso ambos estados tienen
el mismo efecto operativo. No exige recrear ni limpiar las tablas de Windows.
Las réplicas de Otay pueden mostrar `BLOQUEADA` mientras el directorio central
muestra `PENDIENTE`; esto es intencional.

El rol `ADMINISTRADOR` puede administrar ambas sedes; el `GERENTE` solo sus
cuentas permitidas (el gerente de Central tiene ámbito central). Los
`CAJERO` no cambian estados. El backend comprueba permisos: no basta esconder
botones. La activación de Otay se confirma por API, después GET de verificación,
actualización MySQL con comprobación de estado anterior y sincronización.

**Sin transacciones distribuidas:** no es posible garantizar que SQL Server y
MySQL confirmen al mismo instante. Si hay caída después de cambiar Otay,
**no se revierte ficticiamente el libro mayor**. Compara ambos estados y usa
el botón Estado para conciliar de nuevo; nunca repitas depósitos/retiros sin
verificar sus referencias y saldos.

## 2. Apertura automática de cuentas

Todas las cuentas nuevas se crean ACTIVA, tanto en Central como en Otay.
Para Otay, el servicio confirma internamente la apertura remota antes del
commit MySQL. Si falla, se revierte la transacción local y se informa el error.
No existe botón Verificar Otay ni script independiente. PENDIENTE solo se
selecciona explícitamente desde Estado por personal autorizado.

No existe commit distribuido: una caída después del commit remoto pero antes
del local puede dejar una cuenta remota sin directorio. En ese caso se requiere
conciliación técnica antes de repetir; no se eliminan cuentas ni saldos
remotos automáticamente. La emisión de débito y la réplica ocurren después
del commit local y generan aviso si no se confirman. Las cuentas pendientes
anteriores no se modifican masivamente; Estado → Activa sigue disponible.

## 3. Nombres duplicados

La creación de un cliente no debe imponer unicidad sobre `nombre` ni
`nombre_completo`: personas distintas pueden llamarse Fernando. La identidad
bancaria es su `id_cliente_global`, y se valida CURP cuando se proporciona.
El formulario de clientes pide **nombre, apellido paterno y materno**, y
el selector muestra nombre completo y CURP (o sufijo del UUID). El **usuario de
inicio de sesión** y el **correo** sí se deben asignar de forma única.

Si, a pesar de usar usuario y correo diferentes, MySQL rechaza dos clientes
que se llamen igual, ejecuta primero este diagnóstico en el Banco Central:

```bash
python scripts/revisar_unicidad_clientes.py
```

**Solo si encuentra un índice único exclusivo sobre el nombre**, respalda
MySQL y ejecuta `python scripts/revisar_unicidad_clientes.py --aplicar`. No
elimina claves primarias, índices compuestos ni la unicidad CURP. No se
modifica el esquema automáticamente en esta entrega.

## 4. Prueba de presentación en ambos equipos

1. Tailscale conectado en Mac y Windows; API de Otay reiniciada con nuevo
   `sucursal_api/server.py` y `API_OTAY_URL` correcto en Mac.
2. Registra un cliente de prueba (nombre y apellidos completos) en Otay;
   comprueba que la cuenta nueva aparece ACTIVA en Directorio de Cuentas.
3. En Estado, usa PENDIENTE → ACTIVA → PENDIENTE → ACTIVA. Comprueba la
   equivalencia de BLOQUEADA en SQL Server cuando queda pendiente.
4. Intenta cancelar una cuenta con saldo para comprobar que se bloquea, y
   cancela solo una cuenta sin saldo ni crédito usado.
5. En Tarjetas, comprueba Solicitar crédito, y en Cuentas verifica que ya no
   aparece Crear cuenta ni Solicitar crédito.
6. En Operaciones, cambia Banco Central/Otay y busca un titular por nombre
   completo o por sus primeros dígitos de cuenta; selecciona una coincidencia.
7. Crea otro cliente con el mismo primer nombre y distintos apellidos, CURP,
   usuario y correo; ambos deben ser registrables.
8. Con Otay desconectado, comprueba que el alta no se confirma en MySQL.

## 5. Limpieza y conservación

Se retiraron de la distribución: `.venv`, `__pycache__`, `.DS_Store`,
`__MACOSX`, cachés de prueba, código inactivo de creación manual de cuentas,
endpoint de débito manual y referencias visuales anteriores.
Los antiguos ejemplos de PostgreSQL (fuera del alcance de 2 equipos) también
se omiten del ZIP final. Se conservan las rutas y tablas vigentes, SQL de
referencia, pruebas, logo oficial y scripts de diagnóstico útiles.

**Se incluyen archivos `.env` sin secretos; no se incluyen datos de solicitudes de crédito.**
Se guardan en la instalación anterior y deben copiarse individualmente, sin
subir a repositorios públicos. No se ejecutaron migraciones destructivas.
