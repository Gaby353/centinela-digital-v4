"""Conexión MySQL y consultas parametrizadas. Una conexión por solicitud."""

import os
import re
from contextlib import contextmanager
import psycopg
import pymysql
from psycopg.rows import dict_row
from flask import g


INTEGRITY_ERRORS = (pymysql.IntegrityError, psycopg.IntegrityError)


def postgres_enabled():
    return bool(os.getenv("DATABASE_URL"))


def postgres_sql(sql):
    sql = sql.replace("CURDATE()", "CURRENT_DATE")
    sql = sql.replace(" LIKE ", " ILIKE ")
    sql = sql.replace("?,?,?,?,NOW(),?)", "?,?,?,?,CAST(LOCALTIMESTAMP AS text),?)")
    if sql.startswith("INSERT IGNORE INTO"):
        return sql.replace("INSERT IGNORE INTO", "INSERT INTO", 1) + " ON CONFLICT DO NOTHING"
    if " ON DUPLICATE KEY UPDATE " in sql:
        statement, update = sql.split(" ON DUPLICATE KEY UPDATE ", 1)
        table = statement.split()[2].split("(")[0]
        key = {"usuarios": "email", "encuestas": "report_id", "borradores": "user_id",
               "limites_acceso": "bucket"}[table]
        if table == "limites_acceso":
            update = ("attempts=CASE WHEN limites_acceso.window_start < ? THEN 1 ELSE limites_acceso.attempts+1 END,"
                      "window_start=CASE WHEN limites_acceso.window_start < ? THEN EXCLUDED.window_start ELSE limites_acceso.window_start END")
        update = re.sub(r"VALUES\((\w+)\)", r"EXCLUDED.\1", update)
        return f"{statement} ON CONFLICT ({key}) DO UPDATE SET {update}"
    if "LEFT JOIN instituciones" in sql and sql.endswith("FOR UPDATE"):
        return sql + " OF u"
    return sql


def db():
    """Abre la base actualizada; nunca usa las bases anteriores por defecto."""
    # g es una memoria temporal de Flask para esta solicitud HTTP.
    # Reutilizar la conexión evita abrir una nueva por cada consulta SQL.
    if "db" not in g and postgres_enabled():
        g.db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row, prepare_threshold=None,
                               options="-c timezone=America/Mexico_City")
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASS", ""),
            database=os.getenv("DB_NAME", "centinela_digital_v4"),
            # utf8mb4 permite guardar acentos, eñes y caracteres Unicode en los reportes.
            charset="utf8mb4",
            # DictCursor devuelve cada fila como diccionario: podemos leer usuario["email"] en lugar de recordar su posición.
            cursorclass=pymysql.cursors.DictCursor,
            # Las consultas aisladas se confirman al ejecutarse; transaction inicia una agrupación explícita cuando se necesita.
            autocommit=True,
        )
    return g.db


def query(sql, args=(), one=False, write=False):
    """Ejecuta SQL con valores separados del texto de la consulta.

    sql: consulta con ? donde irá cada valor; args: lista de esos valores.
    one=True: devuelve un diccionario o None si no hay resultado.
    Sin one: devuelve una colección de filas, cada una como diccionario.
    write=True: devuelve el ID generado al insertar (no el número de cambios).
    Ejemplo: query('SELECT * FROM usuarios WHERE id=?', [3], one=True).
    """
    # Un cursor envía consultas y recibe filas. with lo cierra al salir del bloque.
    postgres = postgres_enabled()
    if postgres:
        sql = postgres_sql(sql)
    returns_id = postgres and write and sql.startswith((
        "INSERT INTO usuarios(", "INSERT INTO solicitudes(", "INSERT INTO instituciones("
    ))
    if returns_id:
        sql += " RETURNING id"
    with db().cursor() as cursor:
        # PyMySQL usa %s. Le pasamos los valores aparte para evitar inyección SQL.
        # No concatenes datos de formularios dentro del texto de una consulta.
        cursor.execute(sql.replace("?", "%s"), args)
        if write:
            if postgres:
                return cursor.fetchone()["id"] if returns_id else None
            return cursor.lastrowid
        if one:
            return cursor.fetchone()
        return cursor.fetchall()


@contextmanager
def transaction():
    """Confirma una operación completa o revierte todos sus cambios."""
    connection = db()
    if postgres_enabled():
        with connection.transaction():
            yield
        return
    connection.begin()
    try:
        # yield ejecuta el bloque que escribió quien llamó a «with transaction()».
        yield
        # Solo confirma los cambios cuando todo el bloque termina correctamente.
        connection.commit()
    except Exception:
        # Ante un error, deshace el bloque completo y vuelve a comunicar el error.
        connection.rollback()
        raise


def close_db(error=None):
    """Libera la conexión al terminar cada solicitud."""
    # Retira la conexión de la memoria temporal de esta solicitud y permite cerrarla si se llegó a abrir.
    connection = g.pop("db", None)
    if connection:
        connection.close()
