"""Respaldos locales. Restauración exclusivamente en una base NUEVA y aislada.

python backup.py create
python backup.py verify instance/backups/archivo.zip
python backup.py restore instance/backups/archivo.zip --database centinela_restore_prueba
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo
import zipfile
import pymysql
from app import app, ROOT


def mysql_command(program, database=None):
    executable = shutil.which(program) or str(Path("C:/xampp/mysql/bin") / (program + ".exe"))
    if not Path(executable).is_file():
        raise RuntimeError(f"Instala {program} o añádelo a PATH.")
    args = [executable, "--host=" + os.getenv("DB_HOST", "127.0.0.1"), "--port=" + os.getenv("DB_PORT", "3306"), "--user=" + os.getenv("DB_USER", "root"), "--default-character-set=utf8mb4"]
    if database:
        args.append(database)
    return args


def run(args, **kwargs):
    env = dict(os.environ, MYSQL_PWD=os.getenv("DB_PASS", ""))
    result = subprocess.run(args, env=env, stderr=subprocess.PIPE, timeout=300, **kwargs)
    if result.returncode:
        raise RuntimeError("La herramienta MySQL no pudo completar la operación.")


def file_hash(path):
    value = hashlib.sha256()
    with open(path, "rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def create_backup():
    directory = ROOT / "instance/backups"
    directory.mkdir(parents=True, exist_ok=True)
    name = "centinela-" + datetime.now(ZoneInfo("America/Mexico_City")).strftime("%Y%m%d-%H%M%S-%f") + ".zip"
    destination = directory / name
    with tempfile.TemporaryDirectory() as temporary:
        sql = Path(temporary) / "database.sql"
        with sql.open("wb") as output:
            run(mysql_command("mysqldump") + ["--single-transaction", "--quick", "--skip-lock-tables", "--hex-blob", os.getenv("DB_NAME", "centinela_digital_v4")], stdout=output)
        manifest = {"version": 1, "files": {"database.sql": file_hash(sql)}}
        staging = destination.with_suffix(".partial")
        try:
            with zipfile.ZipFile(staging, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.write(sql, "database.sql")
                for path in Path(app.config["UPLOAD_DIR"]).rglob("*"):
                    if path.is_file() and not path.is_symlink():
                        key = "uploads/" + path.relative_to(app.config["UPLOAD_DIR"]).as_posix()
                        # Hashea los bytes archivados, no una segunda lectura que podría cambiar.
                        with archive.open(key, "w") as target, path.open("rb") as source:
                            value = hashlib.sha256()
                            for block in iter(lambda: source.read(1024 * 1024), b""):
                                target.write(block)
                                value.update(block)
                        manifest["files"][key] = value.hexdigest()
                archive.writestr("manifest.json", json.dumps(manifest))
            verify_backup(staging)
            staging.rename(destination)
        except Exception:
            staging.unlink(missing_ok=True)
            raise
    return destination


def verify_backup(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Respaldo con entradas duplicadas.")
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("version") != 1 or "database.sql" not in manifest["files"]:
            raise ValueError("Formato de respaldo no compatible.")
        if set(names) != set(manifest["files"]) | {"manifest.json"}:
            raise ValueError("El contenido no coincide con el manifiesto.")
        for name, expected in manifest["files"].items():
            parts = PurePosixPath(name)
            if parts.is_absolute() or ".." in parts.parts or "\\" in name or ":" in name or not (name == "database.sql" or name.startswith("uploads/")):
                raise ValueError("Ruta inválida en el respaldo.")
            value = hashlib.sha256()
            with archive.open(name) as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    value.update(block)
            if value.hexdigest() != expected:
                raise ValueError("Respaldo dañado: " + name)
    return manifest


def restore_backup(path, database):
    if not re.fullmatch(r"centinela_restore_[a-zA-Z0-9_]{1,40}", database or ""):
        raise ValueError("Usa un nombre nuevo con prefijo centinela_restore_.")
    if database == os.getenv("DB_NAME", "centinela_digital_v4"):
        raise ValueError("No se puede restaurar sobre la base activa.")
    manifest = verify_backup(path)
    destination = ROOT / "instance/restores" / database
    if destination.exists():
        raise ValueError("La carpeta de restauración ya existe.")
    connection = pymysql.connect(host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "3306")), user=os.getenv("DB_USER", "root"), password=os.getenv("DB_PASS", ""), autocommit=True)
    try:
        with connection.cursor() as cursor:
            # CREATE sin IF NOT EXISTS impide sobrescribir bases anteriores.
            cursor.execute(f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        destination.mkdir(parents=True)
        with tempfile.TemporaryDirectory() as temporary, zipfile.ZipFile(path) as archive:
            sql = Path(temporary) / "database.sql"
            with archive.open("database.sql") as source, sql.open("wb") as target:
                shutil.copyfileobj(source, target)
            with sql.open("rb") as source:
                run(mysql_command("mysql", database), stdin=source, stdout=subprocess.DEVNULL)
            for name in manifest["files"]:
                if name.startswith("uploads/"):
                    target = destination / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(name) as source, target.open("wb") as output:
                        shutil.copyfileobj(source, output)
        with connection.cursor() as cursor:
            cursor.execute(f"DELETE FROM `{database}`.sesiones")
            cursor.execute(f"DELETE FROM `{database}`.recuperaciones_acceso")
    finally:
        connection.close()
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["create", "verify", "restore"])
    parser.add_argument("archive", nargs="?")
    parser.add_argument("--database")
    args = parser.parse_args()
    if args.command == "create":
        print("Respaldo verificado:", create_backup())
    elif not args.archive:
        parser.error("Indica el archivo de respaldo.")
    elif args.command == "verify":
        print("Integridad correcta:", len(verify_backup(args.archive)["files"]), "archivos")
    else:
        print("Restaurado en base aislada:", args.database, restore_backup(args.archive, args.database))
