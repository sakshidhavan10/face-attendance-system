"""
Run this script once to set up the database with a default admin user.
Execute: python setup_database.py
"""

import bcrypt
import psycopg2


DB_CONFIG = {
    "dbname": "attendance_system",
    "user": "postgres",
    "password": "ashish7904",
    "host": "localhost",
    "port": "5433",
}


def setup_admin_user():
    """Create or update admin user with proper hashed password."""
    try:
        print(f"Connecting to PostgreSQL on port {DB_CONFIG['port']}...")
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("Connected to database successfully.")

        cursor.execute("SELECT id FROM users WHERE username = 'admin'")
        admin_exists = cursor.fetchone()

        hashed = bcrypt.hashpw("admin123".encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        if admin_exists:
            cursor.execute(
                """
                UPDATE users
                SET password = %s, email = 'admin@school.com', name = 'Administrator', role = 'admin'
                WHERE username = 'admin'
                """,
                (hashed,),
            )
            print("Admin user updated successfully.")
        else:
            cursor.execute(
                """
                INSERT INTO users (username, password, email, name, role)
                VALUES ('admin', %s, 'admin@school.com', 'Administrator', 'admin')
                """,
                (hashed,),
            )
            print("Admin user created successfully.")

        conn.commit()
        cursor.close()
        conn.close()

        print("\nLogin credentials:")
        print("  Username: admin")
        print("  Password: admin123")
        print(f"  Port: {DB_CONFIG['port']}")
    except psycopg2.OperationalError as exc:
        print(f"Connection error: {exc}")
        print("\nTroubleshooting tips:")
        print("1. Make sure PostgreSQL is running on port 5433")
        print("2. Check if database 'attendance_system' exists")
        print("3. Verify your password in DB_CONFIG")
    except Exception as exc:
        print(f"Error: {exc}")


def create_tables_if_not_exist():
    """Create database tables if they don't exist."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(100) UNIQUE NOT NULL,
                password VARCHAR(200) NOT NULL,
                email VARCHAR(200) UNIQUE NOT NULL,
                name VARCHAR(200) NOT NULL,
                role VARCHAR(50) NOT NULL CHECK (role IN ('admin', 'teacher', 'student')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id SERIAL PRIMARY KEY,
                name VARCHAR(200) NOT NULL,
                roll_number VARCHAR(50) UNIQUE NOT NULL,
                class VARCHAR(50),
                email VARCHAR(200),
                phone VARCHAR(30),
                guardian_name VARCHAR(200),
                guardian_phone VARCHAR(30),
                department VARCHAR(100),
                active BOOLEAN DEFAULT TRUE,
                face_encoding TEXT,
                enrolled_by INTEGER REFERENCES users(id),
                enrolled_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance_sessions (
                id SERIAL PRIMARY KEY,
                session_name VARCHAR(150) NOT NULL,
                class_name VARCHAR(50) NOT NULL,
                subject_name VARCHAR(120) NOT NULL,
                teacher_name VARCHAR(200) NOT NULL,
                session_date DATE NOT NULL,
                start_time TIME NOT NULL,
                late_after TIME,
                end_time TIME,
                status VARCHAR(20) NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Closed')),
                created_by INTEGER REFERENCES users(id),
                closed_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id SERIAL PRIMARY KEY,
                student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                attendance_session_id INTEGER REFERENCES attendance_sessions(id) ON DELETE SET NULL,
                date DATE NOT NULL,
                time TIME NOT NULL,
                status VARCHAR(20) DEFAULT 'Present',
                marked_by VARCHAR(50) DEFAULT 'System',
                method VARCHAR(20) DEFAULT 'Face',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        cursor.execute(
            """
            DO $$
            DECLARE constraint_name text;
            BEGIN
                SELECT conname INTO constraint_name
                FROM pg_constraint
                WHERE conrelid = 'attendance'::regclass
                    AND contype = 'u'
                    AND pg_get_constraintdef(oid) = 'UNIQUE (student_id, date)';

                IF constraint_name IS NOT NULL THEN
                    EXECUTE format('ALTER TABLE attendance DROP CONSTRAINT %I', constraint_name);
                END IF;
            END $$;
            """
        )

        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS attendance_unique_session_idx
            ON attendance (student_id, attendance_session_id)
            WHERE attendance_session_id IS NOT NULL
            """
        )
        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS attendance_unique_daily_idx
            ON attendance (student_id, date)
            WHERE attendance_session_id IS NULL
            """
        )

        conn.commit()
        cursor.close()
        conn.close()
        print("Tables created or verified successfully.")
    except Exception as exc:
        print(f"Error creating tables: {exc}")


if __name__ == "__main__":
    print("Face Attendance System - Database Setup")
    print("=" * 50)
    print(f"Using PostgreSQL on port {DB_CONFIG['port']}")
    print("=" * 50)

    create_tables_if_not_exist()
    setup_admin_user()

    print("\nSetup complete! You can now run: python app.py")
