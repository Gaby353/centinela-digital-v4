"""Conexión MySQL y consultas parametrizadas. Una conexión por solicitud."""

import os
from contextlib import contextmanager
import pymysql
from flask import g


def db():
    """Abre la base actualizada; nunca usa las bases anteriores por defecto."""
    # g es una memoria temporal de Flask para esta solicitud HTTP.
    # Reutilizar la conexión evita abrir una nueva por cada consulta SQL.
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
    with db().cursor() as cursor:
        # PyMySQL usa %s. Le pasamos los valores aparte para evitar inyección SQL.
        # No concatenes datos de formularios dentro del texto de una consulta.
        cursor.execute(sql.replace("?", "%s"), args)
        if write:
            return cursor.lastrowid
        if one:
            return cursor.fetchone()
        return cursor.fetchall()


@contextmanager
def transaction():
    """Confirma una operación completa o revierte todos sus cambios."""
    connection = db()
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
