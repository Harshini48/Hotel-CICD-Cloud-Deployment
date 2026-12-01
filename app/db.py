import os
from pathlib import Path

import psycopg2

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "database" / "init.sql"


def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "hotel_db"),
        user=os.getenv("DB_USER", "hotel_user"),
        password=os.getenv("DB_PASSWORD", ""),
        sslmode=os.getenv("DB_SSLMODE", "prefer"),
    )


def initialize_schema():
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    connection = get_connection()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(schema)
    finally:
        connection.close()


def _execute_insert(query, values):
    connection = get_connection()
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(query, values)
    finally:
        connection.close()


def insert_booking(guest_name, email, phone, check_in, check_out, guests, room_type, special_requests):
    _execute_insert(
        """
        INSERT INTO booking_enquiries
            (guest_name, email, phone, check_in, check_out, guests, room_type, special_requests)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (guest_name, email, phone, check_in, check_out, guests, room_type, special_requests),
    )


def insert_contact_message(name, email, message):
    _execute_insert(
        """
        INSERT INTO contact_messages (name, email, message)
        VALUES (%s, %s, %s)
        """,
        (name, email, message),
    )
