import os
import sqlite3
import sys
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2 import sql

BASE_DIR = Path(__file__).resolve().parent
SOURCE_DB = BASE_DIR / "notes.db"
TABLES = (
    "users",
    "colleges",
    "notes",
    "question_papers",
    "assignments",
    "favorites",
    "ratings",
    "comments",
)


def get_sqlite_columns(connection, table):
    return [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]


def get_postgres_columns(cursor, table):
    cursor.execute(
        """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = %s
        ORDER BY ordinal_position
        """,
        (table,),
    )
    return [row[0] for row in cursor.fetchall()]


def sync_id_sequence(cursor, table, schema):
    cursor.execute(
        "SELECT pg_get_serial_sequence(%s, %s)",
        (f"{schema}.{table}", "id"),
    )
    sequence_name = cursor.fetchone()[0]
    if not sequence_name:
        return

    cursor.execute(
        sql.SQL("SELECT MAX({}) FROM {}")
        .format(sql.Identifier("id"), sql.Identifier(table))
    )
    maximum_id = cursor.fetchone()[0]
    if maximum_id is not None:
        cursor.execute(
            "SELECT setval(%s, %s, true)",
            (sequence_name, maximum_id),
        )


def migrate():
    if not SOURCE_DB.exists():
        raise FileNotFoundError(f"Source database not found: {SOURCE_DB}")

    load_dotenv(BASE_DIR / ".env")
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is required")

    sqlite_connection = sqlite3.connect(SOURCE_DB)
    postgres_connection = None
    summaries = {}

    try:
        postgres_connection = psycopg2.connect(database_url)
        with postgres_connection.cursor() as cursor:
            cursor.execute("SELECT current_schema()")
            schema = cursor.fetchone()[0]

            sqlite_columns_by_table = {
                table: get_sqlite_columns(sqlite_connection, table)
                for table in TABLES
            }
            postgres_columns_by_table = {
                table: get_postgres_columns(cursor, table)
                for table in TABLES
            }

            for table in TABLES:
                sqlite_columns = sqlite_columns_by_table[table]
                postgres_columns = postgres_columns_by_table[table]
                columns = [
                    column for column in sqlite_columns if column in postgres_columns
                ]
                if "id" not in columns:
                    raise RuntimeError(
                        f"Table {table} does not have a shared id column"
                    )

                column_sql = sql.SQL(", ").join(
                    sql.Identifier(column) for column in columns
                )
                placeholders = sql.SQL(", ").join(
                    sql.Placeholder() for _ in columns
                )
                insert_statement = sql.SQL(
                    "INSERT INTO {} ({}) VALUES ({}) ON CONFLICT DO NOTHING"
                ).format(
                    sql.Identifier(table),
                    column_sql,
                    placeholders,
                )

                copied = 0
                source_columns = ", ".join(
                    f'"{column.replace(chr(34), chr(34) * 2)}"'
                    for column in columns
                )
                source_query = (
                    f'SELECT {source_columns} FROM "{table.replace(chr(34), chr(34) * 2)}"'
                )
                for row in sqlite_connection.execute(source_query):
                    cursor.execute(insert_statement, row)
                    copied += cursor.rowcount
                summaries[table] = copied

            for table in TABLES:
                sync_id_sequence(cursor, table, schema)

        postgres_connection.commit()
    except Exception:
        if postgres_connection is not None:
            postgres_connection.rollback()
        raise
    finally:
        sqlite_connection.close()
        if postgres_connection is not None:
            postgres_connection.close()

    print("Migration completed successfully.")
    for table in TABLES:
        print(f"{table}: {summaries[table]} rows copied")


def main():
    try:
        migrate()
    except Exception as error:
        print(f"Migration failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
