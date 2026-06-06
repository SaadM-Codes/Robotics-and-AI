# Import necessary libraries
from pathlib import Path
import time
from datetime import datetime

from picamera2 import Picamera2
from ultralytics import YOLO
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ------------------------------------------------------------
# Base paths
# ------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
MODEL_FILE = BASE_DIR / "best_20.pt"

# ------------------------------------------------------------
# Detection settings
# ------------------------------------------------------------

CATEGORIES = ["bear", "cyclist", "fox", "reindeer", "robot", "santa"]
CONFIDENCE = 0.25
IMAGE_SIZE = 320
LOOP_SECONDS = 1.0

# ------------------------------------------------------------
# Database settings
# Fill these with the same database values you use in Streamlit
# ------------------------------------------------------------

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "rover_db",
    "user": "rover_user",
    "password": "rover_pass",
    "sslmode": "disable"
}

TABLE_NAME = "object_detection_log"

# ------------------------------------------------------------
# Database helpers
# ------------------------------------------------------------

# Creating a SQLAlchemy engine using the provided database configuration
def get_engine():
    db_url = URL.create(
        "postgresql+psycopg2",
        username=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        database=DB_CONFIG["dbname"],
        query={"sslmode": DB_CONFIG["sslmode"]},
    )
    return create_engine(db_url, pool_pre_ping=True)

# This function creates the object_detection_log table if it doesn't already exist
def create_table_if_needed(engine):
    create_sql = text(f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
            id BIGSERIAL PRIMARY KEY,
            timestamp TIMESTAMP NOT NULL,
            bear INTEGER NOT NULL DEFAULT 0,
            cyclist INTEGER NOT NULL DEFAULT 0,
            fox INTEGER NOT NULL DEFAULT 0,
            reindeer INTEGER NOT NULL DEFAULT 0,
            robot INTEGER NOT NULL DEFAULT 0,
            santa INTEGER NOT NULL DEFAULT 0,
            total_detections INTEGER NOT NULL DEFAULT 0,
            inference_ms DOUBLE PRECISION,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

    with engine.begin() as conn:
        conn.execute(create_sql)

# This function inserts a new row into the object_detection_log table 
# with the detection counts and inference time
def insert_detection_row(engine, event_time: datetime, counts: dict, inference_ms: float):
    insert_sql = text(f"""
        INSERT INTO {TABLE_NAME} (
            timestamp,
            bear,
            cyclist,
            fox,
            reindeer,
            robot,
            santa,
            total_detections,
            inference_ms
        )
        VALUES (
            :timestamp,
            :bear,
            :cyclist,
            :fox,
            :reindeer,
            :robot,
            :santa,
            :total_detections,
            :inference_ms
        )
    """)

# Prepare the payload for insertion, including the timestamp, 
# counts for each category, total detections, and inference time
    payload = {
        "timestamp": event_time,
        "bear": counts["bear"],
        "cyclist": counts["cyclist"],
        "fox": counts["fox"],
        "reindeer": counts["reindeer"],
        "robot": counts["robot"],
        "santa": counts["santa"],
        "total_detections": sum(counts.values()),
        "inference_ms": inference_ms,
    }

    with engine.begin() as conn:
        conn.execute(insert_sql, payload)


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------

# The main function initializes the model and camera, 
# then enters a loop where it captures frames, runs detection, 
# counts the results, and saves them to the database every second.
def main():
    if not MODEL_FILE.exists():
        raise FileNotFoundError(f"Model file not found: {MODEL_FILE}")

    engine = get_engine()
    create_table_if_needed(engine)

    model = YOLO(str(MODEL_FILE))

    picam2 = Picamera2()
    config = picam2.create_video_configuration(main={"size": (IMAGE_SIZE, IMAGE_SIZE)})
    picam2.configure(config)
    picam2.start()

    print(f"Using model: {MODEL_FILE}")
    print(f"Writing detections to database table: {TABLE_NAME}")
    print("Press Ctrl+C to stop.")

    try:
        while True:
            loop_start = time.time()

            # Capture frame and remove alpha channel if present
            frame = picam2.capture_array()[:, :, :3]

            # Run detection
            infer_start = time.time()
            results = model.predict(
                source=frame,
                conf=CONFIDENCE,
                imgsz=IMAGE_SIZE,
                verbose=False
            )
            inference_ms = round((time.time() - infer_start) * 1000, 2)

            # Start fresh count for this loop
            counts = {cat: 0 for cat in CATEGORIES}

            # Count detections
            if results and len(results) > 0 and results[0].boxes is not None:
                for box in results[0].boxes:
                    class_id = int(box.cls[0])
                    class_name = str(model.names[class_id]).lower()

                    if class_name in counts:
                        counts[class_name] += 1

            event_time = datetime.now()

            # Saving to the database
            try:
                insert_detection_row(engine, event_time, counts, inference_ms)
                print(
                    f"[{event_time.strftime('%Y-%m-%d %H:%M:%S')}] "
                    f"saved -> {counts} | total={sum(counts.values())} | "
                    f"inference={inference_ms} ms"
                )
            except Exception as db_error:
                print(f"Database insert failed: {db_error}")

            # Keep loop close to 1 second
            elapsed = time.time() - loop_start
            sleep_time = max(0, LOOP_SECONDS - elapsed)
            time.sleep(sleep_time)

    except KeyboardInterrupt:
        print("\nStopping detection...")

    finally:
        print("\nReleasing camera resources...")
        picam2.stop()
        picam2.close()
        print("Shutdown complete.")


if __name__ == "__main__":
    main()