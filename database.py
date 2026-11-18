import os

import mysql.connector


def connect():
    return mysql.connector.connect(
        host=os.getenv("FINSCAN_DB_HOST", "localhost"),
        user=os.getenv("FINSCAN_DB_USER", "root"),
        password=os.getenv("FINSCAN_DB_PASSWORD", ""),
        database=os.getenv("FINSCAN_DB_NAME", "mydb"),
        connection_timeout=5,
    )


def create_user(username, email, password_hash):
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, created_at) "
            "VALUES (%s, %s, %s, CURRENT_TIMESTAMP)",
            (username, email, password_hash),
        )
        user_id = cursor.lastrowid
        connection.commit()
        return user_id


def find_user(email):
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT user_id, password_hash FROM users WHERE email = %s",
            (email,),
        )
        return cursor.fetchone()
