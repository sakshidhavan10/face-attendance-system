import os

import cv2

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

if load_dotenv:
    load_dotenv()

DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "attendance_system"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "ashish7904"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", "5433"),
}

SECRET_KEY = os.getenv("SECRET_KEY", "ashish9866")
COOKIE_NAME = os.getenv("COOKIE_NAME", "attendance_system")
COOKIE_EXPIRY_DAYS = int(os.getenv("COOKIE_EXPIRY_DAYS", "30"))
WEB_HOST = os.getenv("WEB_HOST", "127.0.0.1")
WEB_PORT = int(os.getenv("WEB_PORT", "5000"))

FACE_CASCADE_PATH = os.getenv(
    "FACE_CASCADE_PATH",
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml",
)
TRAINING_IMAGES_COUNT = int(os.getenv("TRAINING_IMAGES_COUNT", "15"))
FACE_CONFIDENCE_THRESHOLD = float(os.getenv("FACE_CONFIDENCE_THRESHOLD", "72"))
FACE_MIN_BRIGHTNESS = float(os.getenv("FACE_MIN_BRIGHTNESS", "45"))
FACE_MIN_CONTRAST = float(os.getenv("FACE_MIN_CONTRAST", "22"))
FACE_MIN_SHARPNESS = float(os.getenv("FACE_MIN_SHARPNESS", "55"))
FACE_MATCH_STREAK = int(os.getenv("FACE_MATCH_STREAK", "2"))
