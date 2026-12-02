## Banco Municipal de Tijuana (BMT)

Sistema bancario distribuido desarrollado como proyecto académico para la administración y consulta de operaciones bancarias entre dos sedes: 
Banco Central y Sucursal Otay.

El proyecto implementa una arquitectura cliente-servidor mediante aplicaciones desarrolladas con Python y Flask, 
utilizando dos sistemas gestores de bases de datos diferentes. La comunicación entre ambas sedes se realiza mediante una API REST que intercambia 
información en formato JSON.

**Descripción del proyecto**

El Banco Municipal de Tijuana permite gestionar información y operaciones relacionadas con clientes, 
empleados, cuentas bancarias, transferencias, tarjetas, créditos, saldos y movimientos.

La solución está dividida en dos componentes principales:

- Banco Central: aplicación web principal desarrollada con Flask y conectada a una base de datos MySQL.
  Administra la información central y proporciona las interfaces de gestión.
- Sucursal Otay: aplicación independiente desarrollada con Flask y conectada a SQL Server Express.
  Expone una API REST para atender operaciones y consultas de la sucursal.
La comunicación entre ambos componentes permite intercambiar información y mantener integrados determinados datos de las dos sedes.

## Tecnologías utilizadas

| Tecnología | Uso |
|---|---|
| Python | Lenguaje principal de desarrollo. |
| Flask | Framework para la aplicación web y la API REST. |
| MySQL | Sistema gestor de base de datos del Banco Central. |
| SQL Server Express | Sistema gestor de base de datos de la Sucursal Otay. |
| HTML5 | Estructura de las interfaces. |
| CSS3 | Diseño y presentación visual. |
| JavaScript | Interactividad del frontend. |
| Jinja | Motor de plantillas para las vistas. |
| Waitress | Servidor WSGI para ejecutar las aplicaciones. |
| Tailscale | Conectividad privada entre los equipos de las sedes. |
| JSON / HTTP | Formato y protocolo de comunicación entre aplicaciones. |

## Arquitectura general

La distribución del sistema contempla dos equipos y dos motores de bases de datos:

| Sede | Sistema operativo | Aplicación | Motor de base de datos |
|---|---|---|---|
| Banco Central | macOS | Flask | MySQL |
| Sucursal Otay | Windows | Flask API | SQL Server Express |

La aplicación central se comunica con la API de Otay mediante solicitudes HTTP y respuestas JSON. La conectividad entre los equipos 
puede realizarse mediante una red privada de Tailscale.

## Estructura del repositorio

```text
BANCO/
│
├── app/
│   ├── routes/
│   ├── services/
│   ├── repositories/
│   ├── templates/
│   ├── static/
│   └── config.py
│
├── database/
│   └── Scripts y archivos relacionados con las bases de datos
│
├── data/
│
├── docs/
│   └── Documentación técnica del proyecto
│
├── scripts/
│   └── Herramientas de diagnóstico y administración
│
├── sucursal_api/
│   ├── server.py
│   ├── requirements.txt
│   └── INICIAR_OTAY.bat
│
├── tests/
│   └── Pruebas automatizadas
│
├── requirements.txt
├── run.py
└── README.md
```

## Requisitos del sistema

Para ejecutar el proyecto se requiere lo siguiente:

**Banco Central**

- Python 3.9 o superior.
- MySQL Server instalado y en funcionamiento.
- pip para la instalación de paquetes.
- Acceso a la base de datos central.
- macOS o un entorno compatible con las dependencias del proyecto.

**Sucursal Otay**

- Windows.
- Python 3.9 o superior.
- Microsoft SQL Server Express.
- Microsoft ODBC Driver para SQL Server.
- pip para la instalación de paquetes.
- Acceso a la base de datos local de la sucursal.

**Dependencias de Python**

Las dependencias se encuentran definidas en dos archivos:

*Aplicación central (requirements.txt):*

- Flask 3.x
- python-dotenv
- mysql-connector-python
- pytest
- waitress

*API de Otay (sucursal_api/requirements.txt):*

- Flask 3.x
- python-dotenv
- pyodbc (Windows)
- waitress
Las versiones y rangos de instalación están especificados en los respectivos archivos de dependencias.

**Instalación y ejecución**

*1. Banco Central*
- Clonar o descargar el repositorio:

git clone https://github.com/Pelonito007/BANCO.git
cd BANCO

- Crear un entorno virtual:

python3 -m venv .venv

- Activar el entorno virtual en macOS:

source .venv/bin/activate

- Instalar las dependencias:

python -m pip install -r requirements.txt

Configurar las variables de entorno necesarias para la conexión a MySQL y el funcionamiento de Flask.

- Verificar la conexión con la base de datos:

python scripts/probar_conexion.py

- Ejecutar las pruebas automatizadas:

python -m pytest -q

- Iniciar la aplicación central:

python run.py

- La aplicación estará disponible localmente en:

  http://127.0.0.1:5000

*2. Sucursal Otay*
En el equipo Windows, acceder a la carpeta sucursal_api:

cd sucursal_api

- Crear un entorno virtual:

py -m venv .venv

- Activarlo:

.venv\Scripts\activate

- Instalar las dependencias:

python -m pip install -r requirements.txt

Configurar las variables de entorno necesarias para la conexión a SQL Server Express y la autenticación de la API.

- Iniciar el servicio mediante el archivo proporcionado:

INICIAR_OTAY.bat

Por defecto, la API utiliza el puerto 5101, salvo que se configure otro mediante las variables de entorno correspondientes.

**Comunicación entre sedes**

La aplicación central se comunica con la API de Sucursal Otay mediante endpoints REST. Las solicitudes y respuestas utilizan estructuras JSON.

- La API utiliza una clave de autenticación enviada mediante el encabezado:

X-BMT-API-Key

- Entre sus rutas se encuentran:

| Método | Endpoint | Función |
|---|---|---|
| GET | /api/sucursal/salud | Verificar el estado de la API y la conexión a la base de datos. |
| GET | /api/sucursal/cuentas/<uuid> | Consultar una cuenta. |
| POST | /api/sucursal/cuentas | Registrar la apertura de una cuenta. |
| PATCH | /api/sucursal/cuentas/<uuid>/estado | Actualizar el estado de una cuenta. |
| POST | /api/sucursal/operaciones | Registrar operaciones locales. |
| POST | /api/sucursal/tarjetas | Registrar tarjetas. |
| POST | /api/sucursal/tarjetas/pago | Registrar pagos de tarjetas. |
| GET | /api/sucursal/snapshot | Obtener información autorizada para sincronización. |

Las rutas protegidas requieren la clave configurada para la comunicación entre las aplicaciones.

**Pruebas**

El repositorio contiene pruebas automatizadas mediante pytest, organizadas en la carpeta tests/.

- Para ejecutarlas desde la raíz del proyecto:

python -m pytest -q

Estas pruebas permiten revisar diferentes componentes y comportamientos de la aplicación, 
incluyendo autenticación, accesos, configuración de módulos y funcionalidades del sistema.

**Seguridad y configuración**

Para ejecutar correctamente el proyecto es necesario configurar las credenciales de conexión a las bases de datos y los parámetros de comunicación entre sedes.

Se deben considerar las siguientes medidas:

- Configurar las variables de entorno correspondientes a cada aplicación.
- No publicar contraseñas, claves API ni tokens de autenticación.
- Mantener protegidos los archivos .env.
- Utilizar conexiones privadas y reglas de firewall adecuadas.
- Evitar exponer directamente la API de Otay a Internet.
- Utilizar información ficticia durante las pruebas y demostraciones.

### Consulta de catálogos con Spider

Spider permite consultar desde MariaDB los catálogos de MySQL Central. Se configuró en el contenedor Docker `bmt-spider`, con MariaDB 11.4 y puerto local `3310`. En la base `bmt_spider` se crearon tres tablas con `ENGINE=SPIDER`. Cada tabla consulta su catálogo en `bancotijuanacentral` mediante la conexión `central_bmt`, con permisos de solo lectura.

Con Docker Desktop y MySQL Central en ejecución, inicia el contenedor ya configurado y abre la consola de MariaDB:

```bash
docker start bmt-spider
docker exec -it bmt-spider mariadb -u root -p
```

Dentro de MariaDB, ejecuta estas consultas:

```sql
USE bmt_spider;
SELECT * FROM sucursales_spider;
SELECT * FROM tipos_cuenta_spider;
SELECT * FROM tipos_movimiento_spider;
```

En la prueba se consultaron **2 sucursales, 3 tipos de cuenta y 5 tipos de movimiento** directamente desde MySQL Central.

- **Publicacion de BMT**
  ### Implementación y configuración de Cloudflare Tunnel

Para permitir el acceso externo a la aplicación BMT, se implementó **Cloudflare Tunnel**, una herramienta que permite exponer un servidor que se encuentra ejecutándose localmente a Internet mediante una dirección URL pública, sin necesidad de configurar directamente el router ni abrir puertos de entrada.

**1. Instalación de Cloudflare Tunnel**

Primero, se instaló la herramienta en macOS utilizando Homebrew, mediante el siguiente comando:

brew install cloudflared

Una vez finalizada la instalación, se verificó que estuviera disponible y funcionando correctamente con:

cloudflared --version

El sistema mostró la versión instalada (`2026.11.2`), confirmando que la herramienta estaba lista para utilizarse.

**2. Creación del túnel**

Después, se ejecutó el siguiente comando para establecer la conexión con la aplicación BMT:

cloudflared tunnel --url http://100.120.66.92:5000

Con este comando se indicó a Cloudflare que debía conectarse al servidor local mediante la dirección IP `100.120.66.92` y el puerto `5000`, donde se encontraba disponible la aplicación.

**3. Generación de la URL pública**

Una vez ejecutado el comando, Cloudflare creó automáticamente un túnel temporal y proporcionó una dirección pública con el dominio `trycloudflare.com`.

Esta dirección funciona como un punto de acceso externo hacia la aplicación, permitiendo que otros usuarios puedan intentar ingresar desde diferentes dispositivos y redes sin necesitar conectarse directamente a la red local del equipo donde se ejecuta el proyecto.

Durante las pruebas se generaron dos direcciones públicas diferentes, debido a que el túnel se detuvo y posteriormente se volvió a iniciar.

**4. Verificación de conectividad**

Cloudflare realizó automáticamente una serie de comprobaciones para verificar que la conexión pudiera establecerse correctamente. Entre las pruebas realizadas se encontraron:

- **DNS Resolution:** comprobó que los dominios necesarios de Cloudflare pudieran resolverse correctamente.
- **UDP Connectivity:** verificó la comunicación mediante el protocolo UDP utilizando QUIC.
- **TCP Connectivity:** comprobó que existiera comunicación mediante TCP utilizando HTTP/2.
- **Cloudflare API:** verificó que fuera posible comunicarse con los servicios de Cloudflare.

Todas estas pruebas mostraron el estado `PASS`, y el sistema indicó que el entorno se encontraba saludable (`Environment is healthy`).

**5. Finalización y funcionamiento del túnel**

Para detener el servicio se utilizó la combinación de teclas `Ctrl + C` en la terminal. Esto cerró correctamente la conexión y detuvo el túnel.

Es importante mencionar que se utilizó la modalidad **Quick Tunnel**, por lo que las direcciones generadas son temporales y pueden cambiar cada vez que se crea un nuevo túnel. Además, para mantener disponible el acceso externo, tanto la aplicación local como el proceso de Cloudflare Tunnel deben permanecer en ejecución.


**Autores**
-
Proyecto desarrollado como parte de la materia Tópicos de Base de Datos, de la carrera de Ingeniería Informática del Instituto Tecnológico de Tijuana.

- Arteaga Dolores Sebastian
- Castañeda Garcia Fernando
- Leyva Luque Julian
- Morales Perez Josef Alfredo
- Mejia Lozano Ruben Alexis
- Zanatta Escobedo Jose Luis
