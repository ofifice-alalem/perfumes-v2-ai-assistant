from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

from app.config import get_database_config


@contextmanager
def get_connection():
    config = get_database_config()

    connection = pymysql.connect(
        host=config["host"],
        port=config["port"],
        user=config["user"],
        password=config["password"],
        database=config["database"],
        charset=config["charset"],
        cursorclass=DictCursor,
        connect_timeout=5,
        read_timeout=15,
        write_timeout=5,
        autocommit=True,
    )

    try:
        yield connection
    finally:
        connection.close()


def execute_query(sql, params=None):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchall()
