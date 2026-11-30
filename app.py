"""Centinela Digital: configuración y registro de módulos Flask.

Ejecuta flask run desde esta carpeta. Las rutas públicas, administrativas
y de materiales se agrupan en los Blueprints del paquete server.
create_app permite crear también una instancia separada para las pruebas.
"""

# Al ejecutar este archivo directamente, prepara el entorno antes de importar Flask.
# Al importarlo desde pruebas o WSGI, conserva la fábrica de aplicación habitual.
if __name__ == "__main__":
    import runpy
    from pathlib import Path

    runpy.run_path(str(Path(__file__).with_name("iniciar.py")), run_name="__main__")
    raise SystemExit(0)

import hmac
import os
import secrets
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from flask import Flask, request, session, redirect, send_from_directory
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException
from server.database import close_db

# app.py está en la raíz: parent devuelve la carpeta que contiene este archivo.
ROOT = Path(__file__).resolve().parent


class JSONProvider(DefaultJSONProvider):
    """Preserva las fechas ISO que espera el frontend existente."""

    def default(self, value):
        """Convierte fechas y decimales de MySQL en valores que JavaScript entiende."""
        # isinstance comprueba el tipo. datetime se revisa antes de date porque también es una clase de fecha.
        if isinstance(value, datetime):
            # strftime genera una fecha legible por JavaScript: año-mes-día y hora de 24 horas.
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, date):
            return value.isoformat()
        if isinstance(value, Decimal):
            return float(value)
        # super delega los otros tipos al convertidor original de Flask.
        return super().default(value)


def create_app(test_config=None):
    """Crea la aplicación sin exponer archivos de configuración ni evidencias."""
    # .env es opcional; las variables del proceso tienen prioridad.
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text("utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                # Separa solo en el primer =; una contraseña de MySQL podría contener otros signos iguales.
                key, value = line.split("=", 1)
                # setdefault añade la configuración solo si el proceso no tiene ya ese valor.
                os.environ.setdefault(key.strip(), value.strip())
    # static_folder=None desactiva una carpeta pública automática; definimos explícitamente qué se puede descargar.
    app = Flask(__name__, static_folder=None, instance_path=str(ROOT / "instance"))
    app.json = JSONProvider(app)
    Path(app.instance_path).mkdir(exist_ok=True)
    keyfile = Path(app.instance_path) / "secret.key"
    # La clave firma la cookie: permite detectar si alguien la modificó.
    # Se guarda una sola vez para que las sesiones sobrevivan al reiniciar Flask.
    if not keyfile.exists():
        try:
            # El modo x crea el archivo solo si aún no existe: evita sobrescribir la clave de otra instancia.
            with keyfile.open("x") as file:
                file.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY") or keyfile.read_text(),
        # HttpOnly impide que JavaScript lea la cookie de sesión.
        SESSION_COOKIE_HTTPONLY=True,
        # SameSite limita el envío de la cookie en solicitudes procedentes de otros sitios.
        SESSION_COOKIE_SAMESITE="Strict",
        # Secure exige HTTPS cuando COOKIE_SECURE=1; para desarrollo HTTP local se deja desactivado.
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
        SESSION_COOKIE_NAME="centinela_session",
        # 17 MiB es el máximo de toda la solicitud; la evidencia individual tiene un límite menor de 15 MiB.
        MAX_CONTENT_LENGTH=17 * 1024 * 1024,
        UPLOAD_DIR=os.getenv("UPLOAD_DIR", str(ROOT / "instance/uploads")),
    )
    if test_config:
        app.config.update(test_config)
    Path(app.config["UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)
    # Registra la función de cierre para liberar MySQL al terminar la solicitud, incluso si falla.
    app.teardown_appcontext(close_db)

    @app.before_request
    def protect_mutations():
        """Exige CSRF también en las operaciones públicas que modifican datos."""
        # CSRF es una clave que el frontend recibió de esta misma aplicación.
        # La pedimos también al reportar sin cuenta; no equivale a iniciar sesión.
        if request.path.startswith("/api/") and request.method not in (
            "GET",
            "HEAD",
            "OPTIONS",
        ):
            expected = session.get("csrf", "")
            # compare_digest compara las claves sin revelar cuántos caracteres coinciden por su tiempo de ejecución.
            if not expected or not hmac.compare_digest(
                expected, request.headers.get("X-CSRF-Token", "")
            ):
                return {
                    "error": "La sesión de seguridad venció. Recarga la página."
                }, 403

    @app.after_request
    def security_headers(response):
        """Añade instrucciones al navegador sobre tipos de archivo, enlaces y caché."""
        # nosniff pide al navegador respetar el tipo de archivo indicado por el servidor.
        response.headers["X-Content-Type-Options"] = "nosniff"
        # no-referrer evita enviar la dirección de esta página al abrir enlaces externos.
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
            "frame-src 'self' https://www.google.com https://maps.google.com; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
        )
        if request.path.startswith("/api/"):
            # no-store pide no guardar respuestas de la API en la caché del navegador.
            response.headers["Cache-Control"] = "no-store"
        elif request.path.startswith("/frontend/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    # El decorador registra un manejador para errores HTTP esperados; no los convierte en fallos 500.
    @app.errorhandler(HTTPException)
    def http_error(error):
        """Convierte un error esperado, como 404, en el JSON que lee el frontend."""
        return {"error": error.description}, error.code

    @app.errorhandler(Exception)
    def server_error(error):
        """Registra el fallo en terminal sin mostrar detalles internos al visitante."""
        app.logger.exception("Error al procesar la solicitud")
        return {
            "error": "No se pudo completar la operación. Comprueba la conexión y la instalación de la base."
        }, 500

    @app.get("/")
    def index():
        """Al entrar a la raíz del sitio, abre la interfaz existente."""
        return redirect("/frontend/")

    @app.get("/frontend/")
    def frontend():
        """Entrega index.html; JavaScript decide qué pantalla mostrar."""
        return send_from_directory(ROOT / "frontend", "index.html")

    @app.get("/frontend/static/<path:filename>")
    def assets(filename):
        """Entrega únicamente recursos dentro de frontend/static: CSS, JS y logotipo."""
        return send_from_directory(ROOT / "frontend/static", filename)

    # Los módulos registran una sola implementación de cada operación.
    from server.public import public
    from server.admin import admin
    from server.materials import materials
    from server.improvements import improvements

    from server.workflow import workflow

    app.register_blueprint(workflow, url_prefix="/api")
    app.register_blueprint(public, url_prefix="/api")
    app.register_blueprint(admin, url_prefix="/api")
    app.register_blueprint(materials)
    app.register_blueprint(improvements, url_prefix="/api")

    return app


# flask run detecta esta variable y utiliza los endpoints registrados arriba.
app = create_app()

