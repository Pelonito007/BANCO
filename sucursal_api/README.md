# API Otay — Windows + SQL Server Express

Única sucursal remota activa (ID 2). Mantén tu `.env` ya configurado y tu base
SQL Server. Copia la carpeta `sucursal_api` actualizada a Windows **sin
sobrescribir su `.env`**. Instala con `pip install -r requirements.txt` y
arranca mediante `INICIAR_OTAY.bat` o Waitress escuchando en la IP Tailscale
vigente y el puerto de `SUCURSAL_API_PORT` (5101 predeterminado). En el Mac,
`API_OTAY_URL` debe señalar esa misma IP y puerto.

Todas las rutas requieren `X-BMT-API-Key`, con el token
`SUCURSAL_API_TOKEN` configurado en Windows:

- `GET /api/sucursal/salud`
- `GET /api/sucursal/cuentas/<uuid>`
- `POST /api/sucursal/cuentas`: apertura de cuenta
- `PATCH /api/sucursal/cuentas/<uuid>/estado`: ACTIVA/PENDIENTE/CANCELADA
- `POST /api/sucursal/cuentas/<uuid>/debito-automatico`: emisión idempotente
- `POST /api/sucursal/operaciones`: depósito/retiro de prueba
- `POST /api/sucursal/tarjetas`: tarjeta ficticia de crédito
- `POST /api/sucursal/tarjetas/pago`: pago de crédito
- `GET /api/sucursal/snapshot`: réplicas autorizadas

PENDIENTE se representa como BLOQUEADA en la tabla de SQL Server vigente:
su CHECK admite BLOQUEADA, no PENDIENTE. Las tarjetas guardan solo números
enmascarados; no contienen número real completo, PIN ni CVV.

**Seguridad:** No abras públicamente la API a internet. Utiliza Tailscale y
firewall. Respalda SQL Server antes de sustituir el programa. Esta aplicación
es académica, no se recomienda para operaciones financieras reales.
