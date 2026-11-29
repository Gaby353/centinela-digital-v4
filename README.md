Centinela Digital v4
Sistema web para el registro, seguimiento y gestión de reportes de seguridad ciudadana.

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
