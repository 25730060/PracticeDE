# src/pipelines/helpers/db_helpers.py
import os
import pg8000
import logging

PG_HOST = os.getenv("PG_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("PG_PORT", "5432"))
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "")
PG_DATABASE = os.getenv("PG_DATABASE", "postgres")

def get_db_connection():
    """
    Kết nối PostgreSQL bằng pg8000.
    """
    logging.debug(
        f"Connecting to DB host={PG_HOST}, port={PG_PORT}, db={PG_DATABASE}, user={PG_USER}"
    )
    conn = pg8000.connect(
        host=PG_HOST,
        port=PG_PORT,
        user=PG_USER,
        password=PG_PASSWORD,
        database=PG_DATABASE,
    )
    return conn
