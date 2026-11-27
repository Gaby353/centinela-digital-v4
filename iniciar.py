"""Inicia la aplicación local y abre el navegador; lo utiliza Iniciar-Centinela.bat."""

import importlib.util
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = int(os.getenv("CENTINELA_PORT", "5000"))
if not 1 <= PORT <= 65535:
    raise ValueError("CENTINELA_PORT debe estar entre 1 y 65535.")
URL = f"http://127.0.0.1:{PORT}"


def ensure_local_environment():
    """Redirige cualquier Python de inicio al entorno privado del proyecto."""
    environment = ROOT / ".venv"
    interpreter = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if Path(sys.prefix).resolve() == environment.resolve() and sys.prefix != sys.base_prefix:
        return

    def usable():
        if not interpreter.is_file():
            return False
        try:
            result = subprocess.run(
                [str(interpreter), "-c",
                 "import sys, pip; from pathlib import Path; "
                 "assert sys.prefix != sys.base_prefix; "
                 "assert Path(sys.prefix).resolve() == Path(sys.argv[1]).resolve()",
                 str(environment)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
            )
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    if not usable():
        print("Preparando el entorno virtual privado de Centinela Digital...", flush=True)
        import venv
        venv.EnvBuilder(with_pip=True).create(environment)
        if not usable():
            raise RuntimeError("No se pudo preparar .venv. Comprueba la instalación de Python y los permisos de esta carpeta.")
    print("Usando el entorno virtual de la aplicación.", flush=True)
    raise SystemExit(subprocess.call([str(interpreter), str(ROOT / "iniciar.py"), *sys.argv[1:]], cwd=str(ROOT)))


def prepare_mysql():
    """Arranca el MySQL local de XAMPP si todavía no está escuchando."""
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = int(os.getenv("DB_PORT", "3306"))

    def available():
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            return False

    if available():
        return
    executable = Path("C:/xampp/mysql/bin/mysqld.exe")
    config = Path("C:/xampp/mysql/bin/my.ini")
    if host not in ("localhost", "127.0.0.1") or port != 3306 or not executable.is_file() or not config.is_file():
        raise RuntimeError("No hay conexión con MySQL. Inicia tu servidor y revisa DB_HOST y DB_PORT en .env.")
    print("Iniciando MySQL de XAMPP...")
    process = subprocess.Popen(
        [str(executable), "--defaults-file=" + str(config), "--bind-address=127.0.0.1"],
        cwd=str(executable.parent),
        creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        if available():
            return
        if process.poll() is not None:
            break
        time.sleep(0.25)
    raise RuntimeError("MySQL no pudo iniciar. Revisa C:/xampp/mysql/data/mysql_error.log o el panel de XAMPP.")


def prepare_dependencies():
    """Instala los paquetes necesarios solo cuando falta alguno en este Python."""
    if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        raise RuntimeError("Las dependencias solo se instalan en .venv. Ejecuta Iniciar-Centinela.bat.")
    packages = ("flask", "pymysql", "bcrypt", "filetype", "tzdata")
    # any devuelve True si falta al menos un paquete; find_spec busca el módulo sin importarlo.
    if any(importlib.util.find_spec(package) is None for package in packages):
        print("Instalando dependencias de Flask. La primera vez se necesita internet.")
        subprocess.check_call(
            [
                # Usa el mismo Python que ejecuta este archivo; evita instalar dependencias en otro intérprete.
                sys.executable,
                "-m",
                "pip",
                "install",
                "-r",
                str(ROOT / "requirements.txt"),
            ]
        )


def already_running():
    """Reconoce nuestra API antes de reutilizar el puerto del servidor."""
    import json

    try:
        # Consulta solo la API local con un tiempo máximo; permite reconocer un servidor Centinela ya iniciado.
        with urllib.request.urlopen(URL + "/api/auth", timeout=2) as response:
            payload = json.load(response)
            return isinstance(payload.get("csrf"), str) and "user" in payload
    except Exception:
        return False


def open_when_ready():
    """Espera a que Flask responda para evitar abrir una página de error."""
    for _ in range(50):
        if already_running():
            webbrowser.open(URL + "/frontend/")
            return
        time.sleep(0.2)


def main():
    """Prepara MySQL y ejecuta Flask en la computadora local, sin depurador."""
    ensure_local_environment()
    prepare_dependencies()
    if "--check-install" in sys.argv:
        import flask, pymysql, bcrypt, filetype, tzdata
        print("Instalación correcta. Python: " + sys.executable)
        return
    from app import create_app
    from manage import initialize
    import pymysql

    app = create_app()
    prepare_mysql()
    if already_running():
        webbrowser.open(URL + "/frontend/")
        return
    # Abre una conexión de prueba; with cierra el recurso al terminar, aunque haya un error.
    with socket.socket() as probe:
        # connect_ex devuelve 0 si logra conectarse: significa que alguien ya ocupa el puerto 5000.
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise RuntimeError(
                f"Otra aplicación ocupa el puerto {PORT}. Ciérrala antes de continuar."
            )
    try:
        with app.app_context():
            initialize()
    except pymysql.MySQLError as error:
        raise RuntimeError(
            "No se pudo preparar MySQL. Activa MySQL en XAMPP y revisa la conexión en .env."
        ) from error
    print("\nCentinela Digital: " + URL + "/frontend/")
    print("Mantén esta ventana abierta. Pulsa Ctrl+C para detener la aplicación.\n")
    # El hilo comprueba la disponibilidad y abre el navegador mientras el hilo principal atiende Flask; daemon permite cerrar ambos juntos.
    threading.Thread(target=open_when_ready, daemon=True).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as error:
        print("\nNo se pudo iniciar:", error)
        sys.exit(1)
