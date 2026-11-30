Centinela Digital v4
Sistema web para el registro, seguimiento y gestión de reportes de seguridad ciudadana.

## Flujo de atención de seis etapas

| Etapa | Funciones disponibles |
| --- | --- |
| Registro y reporte | Reporte anónimo o identificado, evidencias privadas, coordenadas opcionales del incidente (manuales o con permiso del navegador), folio y clave de recepción. |
| Evaluación y clasificación | Cuestionario inicial opcional, clasificación orientativa por tipo e indicadores, prioridad automática y avisos al equipo. El responsable conserva la revisión manual. |
| Canalización inteligente | Directorio, reglas por tipo/prioridad/municipio, selección ordenada, historial, asignación a un especialista de la institución y notificaciones internas. |
| Gestión | Asignación y aceptación, notas internas, carga de evidencias desde el expediente y cambios de estado. |
| Seguimiento | Línea de tiempo, tareas y fechas de seguimiento, indicadores de vencimiento, notificaciones, notas entre responsables, CSV e impresión. |
| Cierre y retroalimentación | Resultado de cada cierre, lecciones internas, conservación del historial al reabrir, encuesta y estadísticas para mejora continua. |

En Administración → Canalización automática se crean y activan/desactivan reglas. La prioridad numérica menor gana; en empates se ordena por identificador. Solo se consideran instituciones activas y reglas cuyo creador siga siendo administrador/moderador activo. Sin regla coincidente se conserva el proceso manual. No se incluyen reglas preactivadas para evitar destinos incorrectos.

Si la institución tiene un especialista institucional activo, se asigna el primero por identificador y recibe el aviso en su cuenta. Si no, se avisa a administración para completar la asignación. Las notificaciones son **dentro de la plataforma**, no correo/SMS ni confirmación de recepción externa.

La evaluación es orientativa: peligro inmediato → Urgente; lesiones, amenazas graves, violencia sexual o dos indicadores adicionales → Alta; los demás conservan Media para revisión. No diagnostica ni sustituye la evaluación profesional. Las coordenadas no son obligatorias ni se capturan sin permiso.

## Actualización sin borrar información

Ejecutar `python manage.py init-db` antes de iniciar la nueva versión. El comando crea las tablas adicionales de `database/workflow.sql` y conserva usuarios, reportes, evidencias y catálogos. Es repetible y se ejecuta ya en el `startCommand` de Render. Los casos anteriores mantienen su clasificación; el expediente indica que no tienen cuestionario inicial.

## Administrador desde cualquier computadora

El administrador usa el mismo formulario **Iniciar sesión**, correo y contraseña que cualquier cuenta; sus privilegios se obtienen del rol guardado en el servidor. No hay bloqueo por IP, dispositivo, ubicación ni exclusividad de sesión. Se conservan contraseña, CSRF, vencimiento por inactividad y protección contra intentos repetidos para todos los roles.

Una cuenta creada en MySQL local no existe automáticamente en PostgreSQL de Render. Para el sitio público, la cuenta debe existir en la base de `DATABASE_URL` del servicio. Para crearla sin una consola interactiva:

1. En las variables privadas de Render, configurar `ADMIN_EMAIL`, `ADMIN_PASSWORD` (12–128 caracteres) y, opcionalmente, `ADMIN_NAME`.
2. Desplegar esta versión: `init-db` crea esa cuenta como administrador **solo si no existe**. Nunca sobrescribe contraseñas, reactiva cuentas ni eleva cuentas existentes automáticamente.
3. Iniciar sesión en la URL pública. Después se puede quitar `ADMIN_PASSWORD`; la cuenta existente sigue funcionando y los siguientes despliegues conservan su contraseña.

Si la cuenta ya existe y necesita restablecer contraseña o recibir el rol admin, ejecutar `python manage.py admin` con la conexión a esa misma base desde una consola autorizada. No se incorporan contraseñas al código ni al repositorio. Mantener `SECRET_KEY` estable en Render y `COOKIE_SECURE=1` para HTTPS.

Guardar archivos en una carpeta local o un fork de GitHub no modifica el servicio original. Para publicar hay que integrar los cambios en la rama conectada a Render y comprobar el despliegue. Si el despliegue automático está desactivado, se requiere un despliegue manual.

## Verificación de esta ampliación

- `python -m unittest discover -s tests -v`: pruebas de integración con MySQL real. Crean y eliminan una base aleatoria `centinela_test_*`; requieren permiso para crear bases y no usan la base de producción.
- `python tests/browser_smoke.py`: recorrido de navegador con Playwright (`pip install playwright` y `python -m playwright install chromium`); ejecutar con el proyecto en `PYTHONPATH`. Incluye reporte, acceso, reglas y cierre; guarda capturas locales en `instance/qa`.
- `node tests/postgres_schema.mjs` valida el esquema y las consultas nuevas con PostgreSQL embebido (requiere `@electric-sql/pglite`; admite la ruta del módulo mediante `PGLITE_MODULE`). Esta comprobación no equivale a una prueba del despliegue ni de las credenciales de Render.

Características
Registro público de reportes y evidencias
Seguimiento de reportes por usuarios
Panel administrativo
Gestión de materiales y mejoras
Catálogos y ubicaciones de seguridad
Copias de respaldo
Protección mediante sesiones y validación CSRF
Compatible con MySQL y PostgreSQL
Tecnologías
Python y Flask
JavaScript
HTML y CSS
MySQL / PostgreSQL
Gunicorn
Render
Requisitos
Python 3.10 o superior
PostgreSQL o MySQL
Pip
Instalación local
Clona el repositorio:
bash
git clone https://github.com/Gaby353/centinela-digital-v4.git
cd centinela-digital-v4
Crea y activa un entorno virtual:
bash
python -m venv .venv
Windows:

bash
.venv\Scripts\activate
Linux/macOS:

bash
source .venv/bin/activate
Instala las dependencias:
bash
pip install -r requirements.txt
Copia el archivo de ejemplo:
bash
cp .env.example .env
En Windows:

PowerShell
Copy-Item .env.example .env
Configura las variables de la base de datos:
env
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=centinela_digital_v4
DB_USER=root
DB_PASS=tu_contraseña
COOKIE_SECURE=0
Para PostgreSQL puedes configurar DATABASE_URL.

Inicializar la base de datos
Para MySQL:

bash
python manage.py init-db
Para PostgreSQL:

bash
python manage.py init-db
La aplicación también reconoce DATABASE_URL y ejecuta el esquema correspondiente.

Crear un administrador
Ejecuta:

bash
python manage.py admin
Introduce:

Nombre
Correo electrónico
Contraseña de al menos 12 caracteres
Confirmación de contraseña
La contraseña se almacenará de forma cifrada.

Ejecutar el proyecto
Con Flask:

bash
python app.py
También puedes usar:

bash
python iniciar.py
En Windows puedes ejecutar:

Text
Iniciar-Centinela.bat
La aplicación estará disponible en:

Text
http://127.0.0.1:5000
Scripts disponibles
Windows
Iniciar-Centinela.bat: inicia el proyecto.
Configurar-Administrador.bat: prepara la base de datos y crea el usuario administrador.
Python
bash
python manage.py init-db
python manage.py admin
python iniciar.py
Despliegue en Render
El archivo render.yaml configura un servicio web gratuito con:

Python como entorno de ejecución
Instalación mediante requirements.txt
Inicialización automática de PostgreSQL
Ejecución con Gunicorn
Variable DATABASE_URL
Claves de sesión generadas automáticamente
Cookies seguras habilitadas
Además, se puede incluir el repositorio directamente en Render y desplegarlo usando esta configuración.

Seguridad
Contraseñas cifradas
Protección de mutaciones mediante token CSRF
Cookies HTTPOnly, Secure y SameSite
Cabeceras de seguridad
Validación de datos en el servidor
Rutas administrativas protegidas
Limitación del tamaño de solicitudes y archivos
Estructura del proyecto
Text
centinela-digital-v4/
├── app.py
├── iniciar.py
├── manage.py
├── backup.py
├── requirements.txt
├── render.yaml
├── .env.example
├── database/
│   ├── schema.sql
│   ├── postgres.sql
│   ├── catalogos.json
│   └── security-locations.json
├── frontend/
│   ├── index.html
│   └── static/
└── server/
    ├── admin.py
    ├── database.py
    ├── improvements.py
    ├── materials.py
    ├── passwords.py
    ├── public.py
    └── security.py
