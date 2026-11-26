# Compatibilidad con los esquemas existentes

Este documento describe la compatibilidad de la entrega final. La guía de uso y
estados actualizada está en `CAMBIOS_FINALES_2026_11_26.md`.

- **Dos equipos:** Mac/Banco Central (`id_sucursal=1`, Flask/MySQL) y
  Windows/Otay (`id_sucursal=2`, Flask/SQL Server Express).
- **Sin migración automática:** los cambios de aplicación no ejecutan
  `ALTER TABLE`, `DROP TABLE` ni borran datos. La apertura Otay se confirma
  mediante API; nunca se marca ACTIVA sin confirmación remota.
- **Registro de clientes:** nombre y apellidos completos, identificador UUID,
  usuario y correo únicos para el acceso, cuenta y débito inicial automáticos.
- **Cuentas:** ya no hay botón ni endpoint para crear cuentas individuales;
  administrador y gerente autorizado cambian ACTIVA/PENDIENTE/CANCELADA.
- **Crédito:** la solicitud se inicia en Tarjetas y la autorización se atiende
  en Créditos; los datos locales viven en `data/solicitudes_credito.json`.
- **Operaciones:** el Banco Central tiene su propio servicio local de depósitos
  y retiros (`app/services/central_local.py`); Otay usa su API y replica
  resultados. No se escriben saldos monetarios directamente sobre réplicas.
- **Distribución:** horizontal por sede, vertical por datos y réplicas para
  consulta. Los ejemplos PostgreSQL antiguos no forman parte de la entrega.

Respaldar ambas bases, la carpeta `data/` y los `.env` antes de reemplazar la
aplicación. No se ejecutaron pruebas de conexión a los equipos reales.
