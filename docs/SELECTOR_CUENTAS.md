# Selector unificado de cuentas

Nueva operación, pago de crédito, solicitud de crédito y transferencias utilizan
`app/templates/components/selector_cuenta.html` y el mismo JavaScript.
Se buscan cuentas activas por número o nombre completo a partir de dos caracteres,
con hasta 12 coincidencias por consulta. Cada resultado identifica la sucursal.
La selección transmite el UUID; las rutas de operaciones conservan las validaciones
servidor de permisos y estado. Transferencias permite destinos en ambas sucursales,
pero restringe el origen al alcance del empleado. No se requiere migración SQL.
Si un formulario de transferencia falla, vuelve a seleccionar ambas cuentas.
Prueba manual: buscar por nombre, elegir una cuenta, cambiar el texto (debe obligar
 a elegir otra vez), y realizar transferencias con origen autorizado y destino distinto.
