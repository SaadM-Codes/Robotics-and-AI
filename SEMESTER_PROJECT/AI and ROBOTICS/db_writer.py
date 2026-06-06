# Import necessary libraries
import psycopg2
from datetime import datetime

# Database connection configuration
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "rover_db",
    "user": "rover_user",
    "password": "rover_pass"

}

# Function to establish a connection to the PostgreSQL database
def get_connection():
    return psycopg2.connect(**DB_CONFIG)

# Function to insert telemetry data into the rover_telemetry table
def insert_telemetry(
    lat,
    lon,
    speed,
    battery_percent,
    voltage,
    front,
    left,
    right,
    gps_sat,
    decision
):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Insert telemetry data into the database
        cursor.execute(
            """
            INSERT INTO public.rover_telemetry (
                timestamp,
                latitude,
                longitude,
                speed_m_s,
                battery_percent,
                battery_voltage,
                front_mm,
                left_mm,
                right_mm,
                gps_satellites,
                decision
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                datetime.utcnow(),
                lat,
                lon,
                speed,
                battery_percent,
                voltage,
                front,
                left,
                right,
                gps_sat,
                decision,
            ),
        )

        conn.commit()

# Handling any exceptions that occur during the database operation
    except Exception as e:
        print("insert_telemetry failed:", e)

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# Function to insert log lines into the rover_logs table
def insert_log(log_line):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO public.rover_logs (
                timestamp,
                log_line
            )
            VALUES (%s, %s)
            """,
            (
                datetime.utcnow(),
                log_line,
            ),
        )

        conn.commit()

    except Exception as e:
        print("insert_log failed:", e)

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            # End of db_writer.py