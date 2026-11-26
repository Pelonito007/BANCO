# Banco Central — conexión MySQL

Esta etapa comprueba acceso a la base `bancotijuanacentral`.
No crea ni modifica ninguna tabla ni introduce credenciales reales.

1. Crear el entorno: `python3 -m venv .venv`
2. Activarlo en macOS: `source .venv/bin/activate`
3. Instalar: `python -m pip install -r requirements.txt`
4. Abrir el archivo `.env` incluido
5. Editar `.env` con el usuario y contraseña de MySQL.
   Si usas un servidor en otro puerto, ajustar `DB_PORT`.
6. Verificar: `python scripts/probar_conexion.py`
7. Ejecutar pruebas: `python -m pytest -q`
8. Iniciar Flask: `python run.py`

Si da error 1045, revisar usuario y contraseña. Si da error 2003,
revisar que el servidor MySQL esté activo y que puerto/host sean correctos.

El `.env` incluido puede versionarse únicamente con los campos privados vacíos. No compartir contraseñas,
ni utilizar root en la aplicación final: crear usuario dedicado
con los privilegios mínimos necesarios.
