"""Administración local: python manage.py init-db | admin. Nunca se expone por HTTP."""

import argparse
import getpass
import json
import os
import re
import psycopg
import pymysql
from psycopg import sql as pg_sql
from server.passwords import hash_password
from app import create_app, ROOT
from server.database import postgres_enabled, query
from server.security import valid_email


def initialize():
    """Crea tablas faltantes y catálogos; conserva los registros existentes."""
    if postgres_enabled():
        initialize_postgres()
        return
    name = os.getenv("DB_NAME", "centinela_digital_v4")
    # Limita el nombre de base a letras, números y _ porque los identificadores SQL no aceptan parámetros como los valores.
    if not re.fullmatch(r"[a-zA-Z0-9_]+", name):
        raise ValueError("Nombre de base inválido")
    connection = pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASS", ""),
        charset="utf8mb4",
        autocommit=True,
    )
    sql = (
        (ROOT / "database/schema.sql")
        .read_text("utf8")
        .replace("centinela_digital_v4", name)
    )
    with connection.cursor() as cursor:
        # Este SQL es un archivo propio del proyecto, no texto enviado por usuarios.
        # Divide nuestro esquema en instrucciones separadas por ; y ejecuta cada una. No es un importador SQL genérico.
        for statement in sql.split(";"):
            if statement.strip():
                cursor.execute(statement)
        # Migración repetible: conserva cuentas y reportes de instalaciones anteriores.
        cursor.execute("ALTER TABLE usuarios MODIFY role ENUM('admin','atencion','consulta','ciudadano','moderador','especialista') NOT NULL DEFAULT 'ciudadano'")
        cursor.execute("SHOW COLUMNS FROM usuarios LIKE 'specialty'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE usuarios ADD specialty VARCHAR(120) NULL")
        cursor.execute("SHOW COLUMNS FROM usuarios LIKE 'specialist_type'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE usuarios ADD specialist_type ENUM('profesional','institucion') NOT NULL DEFAULT 'profesional'")
        cursor.execute("SHOW COLUMNS FROM usuarios LIKE 'institution_id'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE usuarios ADD institution_id BIGINT UNSIGNED NULL, ADD CONSTRAINT fk_user_institution FOREIGN KEY (institution_id) REFERENCES instituciones(id)")
        cursor.execute("SHOW COLUMNS FROM canalizaciones LIKE 'status'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE canalizaciones ADD status ENUM('Pendiente','En atención','Concluida','Cancelada') NOT NULL DEFAULT 'Pendiente'")
        cursor.execute("SHOW COLUMNS FROM reportes LIKE 'specialist_id'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE reportes ADD specialist_id BIGINT UNSIGNED NULL, ADD CONSTRAINT fk_report_specialist FOREIGN KEY (specialist_id) REFERENCES usuarios(id) ON DELETE SET NULL")
        for table, column, definition in [
            ("reportes", "assignment_status", "ENUM('Pendiente','Aceptado') NOT NULL DEFAULT 'Pendiente'"),
            ("reportes", "accepted_at", "DATETIME NULL"),
            ("instituciones", "address", "VARCHAR(500) NULL"),
            ("instituciones", "location_key", "VARCHAR(100) NULL UNIQUE"),
            ("canalizaciones", "response", "VARCHAR(2000) NULL"),
            ("canalizaciones", "responded_by", "BIGINT UNSIGNED NULL"),
            ("canalizaciones", "responded_at", "DATETIME NULL"),
        ]:
            cursor.execute(f"SHOW COLUMNS FROM {table} LIKE %s", [column])
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE {table} ADD {column} {definition}")
        for table, rows in json.loads(
            (ROOT / "database/catalogos.json").read_text("utf8")
        ).items():
            cursor.execute("SELECT COUNT(*) FROM " + table)
            if cursor.fetchone()[0]:
                # Si el catálogo ya contiene datos, no los duplicamos ni reemplazamos.
                continue
            for row in rows:
                # Convierte las claves del registro del catálogo en la lista de columnas a insertar.
                fields = list(row)
                cursor.execute(
                    "INSERT INTO "
                    + table
                    + " ("
                    + ",".join(fields)
                    + ") VALUES ("
                    # Genera un marcador %s por columna; los valores se enviarán aparte en la lista siguiente.
                    + ",".join(["%s"] * len(fields))
                    + ")",
                    list(row.values()),
                )
        # Semillas con clave estable: las ediciones hechas desde el panel se conservan.
        for location in json.loads((ROOT / "database/security-locations.json").read_text("utf8")):
            cursor.execute("SELECT id FROM instituciones WHERE location_key=%s", [location["id"]])
            if not cursor.fetchone():
                cursor.execute("INSERT INTO instituciones(name,phone,region,service,source_url,verified_at,address,location_key) VALUES(%s,'',%s,%s,%s,'2026-11-24',%s,%s)", [location["name"], location["municipality"], location["service"], location["source"], location["address"], location["id"]])
    connection.close()
    initialize_workflow()
    bootstrap_administrator()
    print("Base preparada:", name)


def initialize_postgres():
    """Prepara el esquema y los catálogos en la base indicada por DATABASE_URL."""
    with psycopg.connect(os.environ["DATABASE_URL"], prepare_threshold=None) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(4687114)")
            cursor.execute((ROOT / "database/postgres.sql").read_text("utf8"))
            catalogs = json.loads((ROOT / "database/catalogos.json").read_text("utf8"))
            for table, rows in catalogs.items():
                cursor.execute(pg_sql.SQL("SELECT EXISTS (SELECT 1 FROM {})").format(pg_sql.Identifier(table)))
                if cursor.fetchone()[0]:
                    continue
                for row in rows:
                    cursor.execute(
                        pg_sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                            pg_sql.Identifier(table),
                            pg_sql.SQL(",").join(map(pg_sql.Identifier, row)),
                            pg_sql.SQL(",").join(pg_sql.Placeholder() for _ in row),
                        ),
                        list(row.values()),
                    )
                if any("id" in row for row in rows):
                    cursor.execute(
                        pg_sql.SQL("SELECT setval(pg_get_serial_sequence(%s, 'id'), MAX(id)) FROM {}")
                        .format(pg_sql.Identifier(table)),
                        [table],
                    )
            locations = json.loads((ROOT / "database/security-locations.json").read_text("utf8"))
            for location in locations:
                cursor.execute(
                    "INSERT INTO instituciones(name,phone,region,service,source_url,verified_at,address,location_key) "
                    "VALUES(%s,'',%s,%s,%s,'2026-11-24',%s,%s) ON CONFLICT (location_key) DO NOTHING",
                    [location["name"], location["municipality"], location["service"],
                     location["source"], location["address"], location["id"]],
                )
    initialize_workflow()
    bootstrap_administrator()
    print("Base PostgreSQL preparada.")

def initialize_workflow():
    for statement in (ROOT / "database/workflow.sql").read_text("utf8").split(";"):
        if statement.strip():
            query(statement, write=True)


def bootstrap_administrator():
    """Crea una cuenta alojada una sola vez; nunca cambia credenciales existentes."""
    email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("ADMIN_PASSWORD", "")
    if not email and not password:
        return
    if not valid_email(email):
        raise ValueError("ADMIN_EMAIL debe ser un correo válido.")
    existing = query("SELECT role FROM usuarios WHERE email=?", [email], one=True)
    if existing:
        if existing["role"] != "admin":
            raise ValueError("La cuenta configurada ya existe sin rol admin. Usa manage.py admin para autorizar el cambio.")
        return
    if not 12 <= len(password) <= 128:
        raise ValueError("ADMIN_PASSWORD (12 a 128 caracteres) es necesario para crear la cuenta.")
    query("INSERT INTO usuarios(name,email,password_hash,role,active) VALUES(?,?,?,'admin',1)",
          [os.getenv("ADMIN_NAME", "Administración")[:120], email, hash_password(password)], write=True)
    print("Administrador alojado creado. Puede iniciar sesión desde cualquier navegador.")


def administrator():
    """Pide credenciales en terminal; la contraseña se oculta y solo se almacena su hash."""
    name = input("Nombre: ").strip()
    email = input("Correo: ").strip().lower()
    password = getpass.getpass("Contraseña (mínimo 12 caracteres): ")
    # getpass oculta lo escrito; hash_password evita guardar la contraseña original.
    confirm = getpass.getpass("Repite la contraseña: ")
    if (
        len(name) < 2
        or not valid_email(email)
        or len(password) < 12
        or password != confirm
    ):
        raise ValueError("Datos inválidos o contraseñas distintas.")
    query(
        "INSERT INTO usuarios(name,email,password_hash,role,active) VALUES(?,?,?,'admin',1) ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash),role='admin',active=1",
        [name, email, hash_password(password)],
        write=True,
    )
    print("Administrador configurado.")


if __name__ == "__main__":
    # argparse genera la ayuda de terminal y valida los comandos que puede recibir manage.py.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init-db", "admin"])
    args = parser.parse_args()
    app = create_app()
    # Activa el contexto de Flask para que la conexión pueda usar g fuera de una solicitud web.
    with app.app_context():
        if args.command == "init-db":
            initialize()
        else:
            administrator()
