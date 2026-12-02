import os

import mysql.connector

from fish_data import FISH_SPECIES

# open connection to SQL server
def connect():
    return mysql.connector.connect(
        host=os.getenv("FINSCAN_DB_HOST", "localhost"),
        user=os.getenv("FINSCAN_DB_USER", "root"),
        password=os.getenv("FINSCAN_DB_PASSWORD", ""),
        database=os.getenv("FINSCAN_DB_NAME", "mydb"),
        connection_timeout=5,
    )

# creates new acc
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

# finds user email for login
def find_user(email):
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT user_id, password_hash FROM users WHERE email = %s",
            (email,),
        )
        return cursor.fetchone()

# takes fish name and details from fish_data.py
def resolve_species_id(cursor, species_label, species):
    cursor.execute(
        "INSERT INTO species "
        "(common_name, scientific_name, conservation_status, native_status, description, fishing_tips) "
        "VALUES (%s, %s, %s, %s, %s, %s) "
        "ON DUPLICATE KEY UPDATE species_id = species_id",
        (
            species_label,
            species.get("scientific_name"),
            species.get("conservation_status"),
            species.get("native_status"),
            species.get("description"),
            species.get("fishing_tips"),
        ),
    )
    cursor.execute("SELECT species_id FROM species WHERE common_name = %s FOR UPDATE", (species_label,))
    return cursor.fetchone()[0]

# save catch
def create_fish_log(user_id, species_label, confidence, photo):
    species = FISH_SPECIES.get(species_label, {})
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = 'fish_logs' "
            "AND column_name = 'species_species_id'"
        )
        uses_species_table = cursor.fetchone() is not None
        species_id = resolve_species_id(cursor, species_label, species) if uses_species_table else species.get("species_id")
        columns = ["user_id", "users_user_id", "species_id", "species_label", "confidence"]
        values = [user_id, user_id, species_id, species_label, confidence]
        if uses_species_table:
            columns.append("species_species_id")
            values.append(species_id)

        column_list = ", ".join(columns)
        placeholders = ", ".join(["%s"] * len(values))
        cursor.execute(
            f"INSERT INTO fish_logs ({column_list}, identified_at) "
            f"VALUES ({placeholders}, CURRENT_TIMESTAMP)",
            tuple(values),
        )
        log_id = cursor.lastrowid
        cursor.execute(
            "INSERT INTO fish_log_photos (log_id, photo) VALUES (%s, %s)",
            (log_id, photo),
        )
        cursor.execute(
            "UPDATE fish_logs SET image_path = %s WHERE log_id = %s AND users_user_id = %s",
            (f"/log/{log_id}/photo", log_id, user_id),
        )
        connection.commit()

# fetch inidivudal user's logs
def list_fish_logs(user_id):
    with connect() as connection, connection.cursor(dictionary=True) as cursor:
        cursor.execute(
            "SELECT logs.log_id, logs.species_label, logs.confidence, logs.identified_at, "
            "photos.log_id IS NOT NULL AS has_photo "
            "FROM fish_logs AS logs LEFT JOIN fish_log_photos AS photos USING (log_id) "
            "WHERE logs.users_user_id = %s AND logs.user_id = %s "
            "ORDER BY logs.identified_at DESC, logs.log_id DESC",
            (user_id, user_id),
        )
        return cursor.fetchall()

#load photos for each individual log
def find_fish_log_photo(user_id, log_id):
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT photos.photo FROM fish_log_photos AS photos JOIN fish_logs AS logs USING (log_id) "
            "WHERE photos.log_id = %s AND logs.users_user_id = %s AND logs.user_id = %s",
            (log_id, user_id, user_id),
        )
        row = cursor.fetchone()
        return row[0] if row else None
