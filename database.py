from datetime import date, datetime
import traceback

import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor

from config import DB_CONFIG


class Database:
    def __init__(self):
        self.conn = None
        self.cursor = None
        self.ensure_schema()

    def connect(self):
        try:
            self.conn = psycopg2.connect(**DB_CONFIG)
            self.cursor = self.conn.cursor(cursor_factory=RealDictCursor)
            return True
        except Exception as exc:
            print(f"Database connection error: {exc}")
            return False

    def disconnect(self):
        try:
            if self.cursor:
                self.cursor.close()
            if self.conn:
                self.conn.close()
        except Exception as exc:
            print(f"Disconnect error: {exc}")
        finally:
            self.cursor = None
            self.conn = None

    def ensure_schema(self):
        try:
            if not self.connect():
                return False

            self.cursor.execute(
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

            self.cursor.execute(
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

            self.cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS attendance_sessions (
                    id SERIAL PRIMARY KEY,
                    session_name VARCHAR(150) NOT NULL,
                    timetable_slot_id INTEGER,
                    class_name VARCHAR(50) NOT NULL,
                    subject_name VARCHAR(120) NOT NULL,
                    teacher_name VARCHAR(200) NOT NULL,
                    room_name VARCHAR(120),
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

            self.cursor.execute(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM pg_class
                        WHERE relname = 'timetable_slots'
                            AND relkind = 'r'
                    ) THEN
                        CREATE TABLE timetable_slots (
                            id SERIAL PRIMARY KEY,
                            class_name VARCHAR(50) NOT NULL,
                            subject_name VARCHAR(120) NOT NULL,
                            teacher_name VARCHAR(200) NOT NULL,
                            room_name VARCHAR(120),
                            day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
                            start_time TIME NOT NULL,
                            end_time TIME NOT NULL,
                            late_after TIME,
                            active BOOLEAN DEFAULT TRUE,
                            created_by INTEGER REFERENCES users(id),
                            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        );
                    END IF;
                EXCEPTION
                    WHEN duplicate_table OR duplicate_object OR unique_violation THEN
                        NULL;
                END $$;
                """
            )

            self.cursor.execute(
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

            self.cursor.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS phone VARCHAR(30)")
            self.cursor.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS guardian_name VARCHAR(200)")
            self.cursor.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS guardian_phone VARCHAR(30)")
            self.cursor.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS department VARCHAR(100)")
            self.cursor.execute("ALTER TABLE students ADD COLUMN IF NOT EXISTS active BOOLEAN DEFAULT TRUE")
            self.cursor.execute("ALTER TABLE attendance_sessions ADD COLUMN IF NOT EXISTS timetable_slot_id INTEGER")
            self.cursor.execute("ALTER TABLE attendance_sessions ADD COLUMN IF NOT EXISTS room_name VARCHAR(120)")
            self.cursor.execute(
                """
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM information_schema.table_constraints
                        WHERE constraint_name = 'attendance_sessions_timetable_slot_id_fkey'
                            AND table_name = 'attendance_sessions'
                    ) THEN
                        ALTER TABLE attendance_sessions
                        ADD CONSTRAINT attendance_sessions_timetable_slot_id_fkey
                        FOREIGN KEY (timetable_slot_id)
                        REFERENCES timetable_slots(id)
                        ON DELETE SET NULL;
                    END IF;
                END $$;
                """
            )

            self.cursor.execute(
                "ALTER TABLE attendance ADD COLUMN IF NOT EXISTS attendance_session_id INTEGER REFERENCES attendance_sessions(id) ON DELETE SET NULL"
            )
            self.cursor.execute("ALTER TABLE attendance ADD COLUMN IF NOT EXISTS method VARCHAR(20) DEFAULT 'Face'")
            self.cursor.execute("ALTER TABLE attendance ADD COLUMN IF NOT EXISTS notes TEXT")

            self.cursor.execute(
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

            self.cursor.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS attendance_unique_session_idx
                ON attendance (student_id, attendance_session_id)
                WHERE attendance_session_id IS NOT NULL
                """
            )
            self.cursor.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS attendance_unique_daily_idx
                ON attendance (student_id, date)
                WHERE attendance_session_id IS NULL
                """
            )
            self.cursor.execute(
                "CREATE INDEX IF NOT EXISTS attendance_date_idx ON attendance (date DESC)"
            )
            self.cursor.execute(
                "CREATE INDEX IF NOT EXISTS attendance_session_idx ON attendance (attendance_session_id)"
            )
            self.cursor.execute(
                "CREATE INDEX IF NOT EXISTS attendance_sessions_date_idx ON attendance_sessions (session_date DESC)"
            )
            self.cursor.execute(
                "CREATE INDEX IF NOT EXISTS timetable_slots_day_idx ON timetable_slots (day_of_week, class_name, start_time)"
            )
            self.cursor.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS timetable_slots_unique_idx
                ON timetable_slots (class_name, day_of_week, start_time, subject_name)
                """
            )
            self.cursor.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS attendance_sessions_unique_schedule_idx
                ON attendance_sessions (class_name, session_date, start_time, subject_name)
                """
            )

            self.conn.commit()
            self.disconnect()
            return True
        except Exception as exc:
            print(f"Schema setup error: {exc}")
            traceback.print_exc()
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return False

    # User management
    def get_user(self, username):
        try:
            self.connect()
            self.cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
            result = self.cursor.fetchone()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting user: {exc}")
            self.disconnect()
            return None

    def get_all_users(self):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT id, username, password, email, name, role, created_at
                FROM users
                ORDER BY created_at DESC
                """
            )
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting users: {exc}")
            self.disconnect()
            return None

    def create_user(self, username, password, email, name, role):
        try:
            hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            self.connect()
            self.cursor.execute(
                """
                INSERT INTO users (username, password, email, name, role)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (username, hashed, email, name, role),
            )
            result = self.cursor.fetchone()
            self.conn.commit()
            self.disconnect()
            return result["id"] if result else None
        except Exception as exc:
            print(f"Error creating user: {exc}")
            self.disconnect()
            return None

    def verify_password(self, username, password):
        try:
            user = self.get_user(username)
            if not user or "password" not in user:
                return False
            return bcrypt.checkpw(password.encode("utf-8"), user["password"].encode("utf-8"))
        except Exception as exc:
            print(f"Error verifying password: {exc}")
            return False

    def delete_user(self, user_id):
        try:
            self.connect()
            self.cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
            self.conn.commit()
            self.disconnect()
            return True
        except Exception as exc:
            print(f"Error deleting user: {exc}")
            self.disconnect()
            return False

    # Student management
    def add_student(
        self,
        name,
        roll_number,
        class_name,
        email,
        face_encoding,
        enrolled_by,
        phone=None,
        guardian_name=None,
        guardian_phone=None,
        department=None,
        active=True,
    ):
        try:
            self.connect()
            self.cursor.execute("SELECT id FROM students WHERE roll_number = %s", (roll_number,))
            if self.cursor.fetchone():
                self.disconnect()
                return None

            self.cursor.execute(
                """
                INSERT INTO students (
                    name, roll_number, class, email, phone, guardian_name,
                    guardian_phone, department, active, face_encoding, enrolled_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    name,
                    roll_number,
                    class_name,
                    email,
                    phone,
                    guardian_name,
                    guardian_phone,
                    department,
                    active,
                    face_encoding,
                    enrolled_by,
                ),
            )
            result = self.cursor.fetchone()
            self.conn.commit()
            self.disconnect()
            return result["id"] if result else None
        except Exception as exc:
            print(f"Error adding student: {exc}")
            self.disconnect()
            return None

    def get_all_students(self, active_only=False):
        try:
            self.connect()
            query = "SELECT * FROM students"
            params = []
            if active_only:
                query += " WHERE active = TRUE"
            query += " ORDER BY active DESC, name"
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting students: {exc}")
            self.disconnect()
            return None

    def get_student(self, student_id):
        connected = self.conn is not None and not self.conn.closed
        try:
            if not connected:
                self.connect()
            self.cursor.execute("SELECT * FROM students WHERE id = %s", (student_id,))
            result = self.cursor.fetchone()
            if not connected:
                self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting student: {exc}")
            if not connected:
                self.disconnect()
            return None

    def get_student_by_roll(self, roll_number):
        try:
            self.connect()
            self.cursor.execute("SELECT * FROM students WHERE roll_number = %s", (roll_number,))
            result = self.cursor.fetchone()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting student by roll: {exc}")
            self.disconnect()
            return None

    def get_students_by_class(self, class_name, active_only=True):
        try:
            self.connect()
            query = "SELECT * FROM students WHERE class = %s"
            params = [class_name]
            if active_only:
                query += " AND active = TRUE"
            query += " ORDER BY roll_number, name"
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting students by class: {exc}")
            self.disconnect()
            return []

    def update_student_face_encoding(self, student_id, face_encoding):
        try:
            self.connect()
            self.cursor.execute(
                "UPDATE students SET face_encoding = %s WHERE id = %s",
                (face_encoding, student_id),
            )
            self.conn.commit()
            self.disconnect()
            return True
        except Exception as exc:
            print(f"Error updating student face data: {exc}")
            self.disconnect()
            return False

    def delete_student(self, student_id):
        try:
            self.connect()
            self.cursor.execute("DELETE FROM attendance WHERE student_id = %s", (student_id,))
            self.cursor.execute(
                "DELETE FROM students WHERE id = %s RETURNING name, roll_number",
                (student_id,),
            )
            result = self.cursor.fetchone()
            if not result:
                self.conn.rollback()
                self.disconnect()
                return False, None
            self.conn.commit()
            self.disconnect()
            return True, result["name"]
        except Exception as exc:
            print(f"Error deleting student: {exc}")
            traceback.print_exc()
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return False, None

    def delete_multiple_students(self, student_ids):
        success_count = 0
        failed_ids = []
        for student_id in student_ids:
            success, _ = self.delete_student(student_id)
            if success:
                success_count += 1
            else:
                failed_ids.append(student_id)
        return success_count, failed_ids

    def get_student_face_samples_count(self, student_id):
        try:
            self.connect()
            self.cursor.execute("SELECT face_encoding FROM students WHERE id = %s", (student_id,))
            result = self.cursor.fetchone()
            self.disconnect()
            return bool(result and result["face_encoding"])
        except Exception as exc:
            print(f"Error checking face samples: {exc}")
            self.disconnect()
            return False

    def get_student_statistics(self, student_id):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT
                    COUNT(*) AS total_records,
                    COUNT(CASE WHEN status IN ('Present', 'Late') THEN 1 END) AS attended_records,
                    COUNT(CASE WHEN status = 'Late' THEN 1 END) AS late_records,
                    COUNT(CASE WHEN status = 'Absent' THEN 1 END) AS absent_records
                FROM attendance
                WHERE student_id = %s
                """,
                (student_id,),
            )
            result = self.cursor.fetchone()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting student statistics: {exc}")
            self.disconnect()
            return None

    # Timetable management
    def create_timetable_slot(
        self,
        class_name,
        subject_name,
        teacher_name,
        day_of_week,
        start_time,
        end_time,
        late_after_time=None,
        room_name=None,
        created_by=None,
        active=True,
    ):
        try:
            self.connect()
            self.cursor.execute(
                """
                INSERT INTO timetable_slots (
                    class_name, subject_name, teacher_name, room_name, day_of_week,
                    start_time, end_time, late_after, active, created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    class_name,
                    subject_name,
                    teacher_name,
                    room_name,
                    day_of_week,
                    start_time,
                    end_time,
                    late_after_time,
                    active,
                    created_by,
                ),
            )
            result = self.cursor.fetchone()
            self.conn.commit()
            self.disconnect()
            return result["id"] if result else None
        except Exception as exc:
            print(f"Error creating timetable slot: {exc}")
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return None

    def get_timetable_slot(self, slot_id):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT *
                FROM timetable_slots
                WHERE id = %s
                """,
                (slot_id,),
            )
            result = self.cursor.fetchone()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting timetable slot: {exc}")
            self.disconnect()
            return None

    def get_timetable_slots(self, class_name=None, day_of_week=None, active_only=False):
        try:
            self.connect()
            query = """
                SELECT *
                FROM timetable_slots
                WHERE 1 = 1
            """
            params = []
            if class_name:
                query += " AND class_name = %s"
                params.append(class_name)
            if day_of_week is not None:
                query += " AND day_of_week = %s"
                params.append(day_of_week)
            if active_only:
                query += " AND active = TRUE"
            query += " ORDER BY class_name, day_of_week, start_time, subject_name"
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting timetable slots: {exc}")
            self.disconnect()
            return []

    def delete_timetable_slot(self, slot_id):
        try:
            self.connect()
            self.cursor.execute(
                "DELETE FROM timetable_slots WHERE id = %s RETURNING subject_name, class_name",
                (slot_id,),
            )
            result = self.cursor.fetchone()
            if not result:
                self.conn.rollback()
                self.disconnect()
                return False, None
            self.conn.commit()
            self.disconnect()
            return True, f"{result['subject_name']} - {result['class_name']}"
        except Exception as exc:
            print(f"Error deleting timetable slot: {exc}")
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return False, None

    def get_timetable_slots_for_date(self, session_date, class_name=None, active_only=True):
        weekday = session_date.weekday()
        return self.get_timetable_slots(class_name=class_name, day_of_week=weekday, active_only=active_only)

    def create_session_from_timetable(self, slot_id, session_date, created_by, teacher_name=None):
        slot = self.get_timetable_slot(slot_id)
        if not slot:
            return {"success": False, "message": "Timetable slot not found.", "session_id": None}

        session_name = f"{slot['subject_name']} - {slot['class_name']}"
        final_teacher = teacher_name or slot["teacher_name"]

        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT id
                FROM attendance_sessions
                WHERE class_name = %s
                    AND subject_name = %s
                    AND session_date = %s
                    AND start_time = %s
                """,
                (slot["class_name"], slot["subject_name"], session_date, slot["start_time"]),
            )
            existing = self.cursor.fetchone()
            if existing:
                self.disconnect()
                return {
                    "success": True,
                    "message": "Attendance session already exists for this timetable slot.",
                    "session_id": existing["id"],
                }

            self.cursor.execute(
                """
                INSERT INTO attendance_sessions (
                    session_name, timetable_slot_id, class_name, subject_name, teacher_name,
                    room_name, session_date, start_time, late_after, end_time, created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    session_name,
                    slot_id,
                    slot["class_name"],
                    slot["subject_name"],
                    final_teacher,
                    slot.get("room_name"),
                    session_date,
                    slot["start_time"],
                    slot.get("late_after"),
                    slot["end_time"],
                    created_by,
                ),
            )
            result = self.cursor.fetchone()
            self.conn.commit()
            self.disconnect()
            return {
                "success": True,
                "message": "Attendance session created from timetable.",
                "session_id": result["id"] if result else None,
            }
        except Exception as exc:
            print(f"Error creating session from timetable: {exc}")
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return {"success": False, "message": "Could not create session from timetable.", "session_id": None}

    # Session management
    def create_attendance_session(
        self,
        session_name,
        class_name,
        subject_name,
        teacher_name,
        session_date,
        start_time,
        late_after_time,
        created_by,
        end_time=None,
        room_name=None,
        timetable_slot_id=None,
    ):
        try:
            self.connect()
            self.cursor.execute(
                """
                INSERT INTO attendance_sessions (
                    session_name, timetable_slot_id, class_name, subject_name, teacher_name,
                    room_name, session_date, start_time, late_after, end_time, created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    session_name,
                    timetable_slot_id,
                    class_name,
                    subject_name,
                    teacher_name,
                    room_name,
                    session_date,
                    start_time,
                    late_after_time,
                    end_time,
                    created_by,
                ),
            )
            result = self.cursor.fetchone()
            self.conn.commit()
            self.disconnect()
            return result["id"] if result else None
        except Exception as exc:
            print(f"Error creating attendance session: {exc}")
            self.disconnect()
            return None

    def get_session(self, session_id):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT sess.*,
                    COUNT(a.id) FILTER (WHERE a.status = 'Present') AS present_count,
                    COUNT(a.id) FILTER (WHERE a.status = 'Late') AS late_count,
                    COUNT(a.id) FILTER (WHERE a.status = 'Absent') AS absent_count,
                    COUNT(a.id) AS total_marked
                FROM attendance_sessions sess
                LEFT JOIN attendance a ON a.attendance_session_id = sess.id
                WHERE sess.id = %s
                GROUP BY sess.id
                """,
                (session_id,),
            )
            result = self.cursor.fetchone()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting session: {exc}")
            self.disconnect()
            return None

    def get_sessions(self, session_date=None, class_name=None, status=None):
        try:
            self.connect()
            query = """
                SELECT sess.*,
                    COUNT(a.id) FILTER (WHERE a.status = 'Present') AS present_count,
                    COUNT(a.id) FILTER (WHERE a.status = 'Late') AS late_count,
                    COUNT(a.id) FILTER (WHERE a.status = 'Absent') AS absent_count,
                    COUNT(a.id) AS total_marked
                FROM attendance_sessions sess
                LEFT JOIN attendance a ON a.attendance_session_id = sess.id
                WHERE 1 = 1
            """
            params = []
            if session_date:
                query += " AND sess.session_date = %s"
                params.append(session_date)
            if class_name:
                query += " AND sess.class_name = %s"
                params.append(class_name)
            if status:
                query += " AND sess.status = %s"
                params.append(status)
            query += " GROUP BY sess.id ORDER BY sess.session_date DESC, sess.start_time DESC, sess.created_at DESC"
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting sessions: {exc}")
            self.disconnect()
            return []

    def get_active_sessions(self, session_date=None):
        return self.get_sessions(session_date=session_date or date.today(), status="Open")

    def close_attendance_session(self, session_id, marked_by="System"):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT *
                FROM attendance_sessions
                WHERE id = %s
                """,
                (session_id,),
            )
            session = self.cursor.fetchone()
            if not session:
                self.disconnect()
                return {"success": False, "message": "Session not found.", "absent_marked": 0}

            if session["status"] == "Closed":
                self.disconnect()
                return {"success": False, "message": "Session is already closed.", "absent_marked": 0}

            session_time = session["end_time"] or datetime.now().time().strftime("%H:%M:%S")
            notes = f"Auto-marked absent when session closed by {marked_by}"

            self.cursor.execute(
                """
                INSERT INTO attendance (
                    student_id, attendance_session_id, date, time, status, marked_by, method, notes
                )
                SELECT
                    s.id,
                    %s,
                    %s,
                    %s,
                    'Absent',
                    %s,
                    'System',
                    %s
                FROM students s
                WHERE s.class = %s
                    AND s.active = TRUE
                    AND NOT EXISTS (
                        SELECT 1
                        FROM attendance a
                        WHERE a.student_id = s.id
                            AND a.attendance_session_id = %s
                    )
                """,
                (
                    session_id,
                    session["session_date"],
                    session_time,
                    marked_by,
                    notes,
                    session["class_name"],
                    session_id,
                ),
            )
            absent_marked = self.cursor.rowcount

            self.cursor.execute(
                """
                UPDATE attendance_sessions
                SET status = 'Closed', closed_at = CURRENT_TIMESTAMP
                WHERE id = %s
                """,
                (session_id,),
            )
            self.conn.commit()
            self.disconnect()
            return {
                "success": True,
                "message": "Session closed successfully.",
                "absent_marked": absent_marked,
            }
        except Exception as exc:
            print(f"Error closing attendance session: {exc}")
            traceback.print_exc()
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return {"success": False, "message": "Could not close session.", "absent_marked": 0}

    def get_session_summary(self, session_id):
        session = self.get_session(session_id)
        if not session:
            return None
        total_students = len(self.get_students_by_class(session["class_name"], active_only=True))
        attended = (session.get("present_count") or 0) + (session.get("late_count") or 0)
        return {
            "session": session,
            "total_students": total_students,
            "present_count": session.get("present_count") or 0,
            "late_count": session.get("late_count") or 0,
            "absent_count": session.get("absent_count") or 0,
            "attended_count": attended,
            "attendance_rate": round((attended / total_students) * 100, 1) if total_students else 0,
        }

    # Attendance management
    def mark_attendance(
        self,
        student_id,
        date_obj,
        time_str,
        status="Present",
        session_id=None,
        marked_by="System",
        method="Face",
        notes=None,
    ):
        try:
            self.connect()
            self.cursor.execute(
                "SELECT id, name, roll_number, class, active FROM students WHERE id = %s",
                (student_id,),
            )
            student = self.cursor.fetchone()
            if not student:
                self.disconnect()
                return {
                    "success": False,
                    "status": "student_not_found",
                    "attendance_id": None,
                    "message": "Student not found.",
                }

            if not student.get("active", True):
                self.disconnect()
                return {
                    "success": False,
                    "status": "inactive_student",
                    "attendance_id": None,
                    "message": "Student is inactive.",
                }

            session = None
            if session_id:
                self.cursor.execute(
                    """
                    SELECT *
                    FROM attendance_sessions
                    WHERE id = %s
                    """,
                    (session_id,),
                )
                session = self.cursor.fetchone()
                if not session:
                    self.disconnect()
                    return {
                        "success": False,
                        "status": "session_not_found",
                        "attendance_id": None,
                        "message": "Attendance session not found.",
                    }
                if session["status"] != "Open":
                    self.disconnect()
                    return {
                        "success": False,
                        "status": "session_closed",
                        "attendance_id": None,
                        "message": "Attendance session is closed.",
                    }
                if student.get("class") != session.get("class_name"):
                    self.disconnect()
                    return {
                        "success": False,
                        "status": "class_mismatch",
                        "attendance_id": None,
                        "message": "Student does not belong to the selected class session.",
                    }

            if session_id:
                self.cursor.execute(
                    "SELECT id, status FROM attendance WHERE student_id = %s AND attendance_session_id = %s",
                    (student_id, session_id),
                )
            else:
                self.cursor.execute(
                    "SELECT id, status FROM attendance WHERE student_id = %s AND date = %s AND attendance_session_id IS NULL",
                    (student_id, date_obj),
                )
            existing = self.cursor.fetchone()
            if existing:
                self.disconnect()
                return {
                    "success": False,
                    "status": "already_marked",
                    "attendance_id": existing["id"],
                    "message": "attendance marked already",
                }

            self.cursor.execute(
                """
                INSERT INTO attendance (
                    student_id, attendance_session_id, date, time, status, marked_by, method, notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (student_id, session_id, date_obj, time_str, status, marked_by, method, notes),
            )
            result = self.cursor.fetchone()
            self.conn.commit()
            self.disconnect()
            return {
                "success": bool(result),
                "status": "marked" if result else "error",
                "attendance_id": result["id"] if result else None,
                "message": "Attendance marked successfully." if result else "Could not mark attendance.",
            }
        except Exception as exc:
            print(f"Error marking attendance: {exc}")
            traceback.print_exc()
            try:
                self.conn.rollback()
            except Exception:
                pass
            self.disconnect()
            return {
                "success": False,
                "status": "error",
                "attendance_id": None,
                "message": "Could not mark attendance.",
            }

    def get_today_attendance(self, date_obj, session_id=None):
        try:
            self.connect()
            query = """
                SELECT
                    a.*,
                    s.name,
                    s.roll_number,
                    s.class,
                    sess.session_name,
                    sess.subject_name,
                    sess.teacher_name,
                    sess.status AS session_status
                FROM attendance a
                JOIN students s ON a.student_id = s.id
                LEFT JOIN attendance_sessions sess ON a.attendance_session_id = sess.id
                WHERE a.date = %s
            """
            params = [date_obj]
            if session_id:
                query += " AND a.attendance_session_id = %s"
                params.append(session_id)
            query += " ORDER BY a.time DESC, s.name"
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting daily attendance: {exc}")
            self.disconnect()
            return None

    def get_filtered_attendance(
        self,
        date_obj=None,
        student_id=None,
        class_name=None,
        session_id=None,
        status=None,
    ):
        try:
            self.connect()
            query = """
                SELECT
                    a.*,
                    s.name,
                    s.roll_number,
                    s.class,
                    sess.session_name,
                    sess.subject_name,
                    sess.teacher_name,
                    sess.session_date,
                    sess.status AS session_status
                FROM attendance a
                JOIN students s ON a.student_id = s.id
                LEFT JOIN attendance_sessions sess ON a.attendance_session_id = sess.id
                WHERE 1 = 1
            """
            params = []
            if date_obj:
                query += " AND a.date = %s"
                params.append(date_obj)
            if student_id:
                query += " AND a.student_id = %s"
                params.append(student_id)
            if class_name:
                query += " AND s.class = %s"
                params.append(class_name)
            if session_id:
                query += " AND a.attendance_session_id = %s"
                params.append(session_id)
            if status:
                query += " AND a.status = %s"
                params.append(status)
            query += " ORDER BY a.date DESC, COALESCE(sess.start_time, a.time) DESC, a.time DESC"
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting filtered attendance: {exc}")
            self.disconnect()
            return None

    def get_student_attendance(self, student_id):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT
                    a.*,
                    sess.session_name,
                    sess.subject_name,
                    sess.teacher_name,
                    sess.class_name
                FROM attendance a
                LEFT JOIN attendance_sessions sess ON a.attendance_session_id = sess.id
                WHERE a.student_id = %s
                ORDER BY a.date DESC, a.time DESC
                """,
                (student_id,),
            )
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error getting student attendance: {exc}")
            self.disconnect()
            return None

    def update_attendance_status(self, attendance_id, status):
        try:
            self.connect()
            self.cursor.execute(
                "UPDATE attendance SET status = %s WHERE id = %s",
                (status, attendance_id),
            )
            self.conn.commit()
            self.disconnect()
            return True
        except Exception as exc:
            print(f"Error updating attendance status: {exc}")
            self.disconnect()
            return False

    def get_attendance_report(self, start_date, end_date, class_name=None):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT
                    s.id,
                    s.name,
                    s.roll_number,
                    s.class,
                    COUNT(a.id) FILTER (WHERE a.status IN ('Present', 'Late')) AS attended_sessions,
                    COUNT(a.id) FILTER (WHERE a.status = 'Late') AS late_sessions,
                    COUNT(a.id) FILTER (WHERE a.status = 'Absent') AS absent_sessions
                FROM students s
                LEFT JOIN attendance a
                    ON s.id = a.student_id
                    AND a.date BETWEEN %s AND %s
                WHERE (%s IS NULL OR s.class = %s)
                GROUP BY s.id, s.name, s.roll_number, s.class
                ORDER BY s.class, s.roll_number, s.name
                """,
                (start_date, end_date, class_name, class_name),
            )
            result = self.cursor.fetchall()

            total_sessions_by_class = {}
            self.cursor.execute(
                """
                SELECT class_name, COUNT(*) AS total_sessions
                FROM attendance_sessions
                WHERE session_date BETWEEN %s AND %s
                    AND (%s IS NULL OR class_name = %s)
                GROUP BY class_name
                """,
                (start_date, end_date, class_name, class_name),
            )
            for row in self.cursor.fetchall():
                total_sessions_by_class[row["class_name"]] = row["total_sessions"]

            if not total_sessions_by_class:
                self.cursor.execute(
                    """
                    SELECT class, COUNT(DISTINCT date) AS total_days
                    FROM attendance
                    JOIN students ON attendance.student_id = students.id
                    WHERE date BETWEEN %s AND %s
                        AND (%s IS NULL OR students.class = %s)
                    GROUP BY class
                    """,
                    (start_date, end_date, class_name, class_name),
                )
                for row in self.cursor.fetchall():
                    total_sessions_by_class[row["class"]] = row["total_days"]

            for row in result:
                row["total_sessions"] = total_sessions_by_class.get(row["class"], 0)
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error generating attendance report: {exc}")
            self.disconnect()
            return None

    def get_session_report(self, start_date, end_date, class_name=None, status=None):
        try:
            self.connect()
            query = """
                SELECT
                    sess.id,
                    sess.session_name,
                    sess.subject_name,
                    sess.class_name,
                    sess.teacher_name,
                    sess.session_date,
                    sess.start_time,
                    sess.status,
                    COUNT(a.id) FILTER (WHERE a.status = 'Present') AS present_count,
                    COUNT(a.id) FILTER (WHERE a.status = 'Late') AS late_count,
                    COUNT(a.id) FILTER (WHERE a.status = 'Absent') AS absent_count,
                    COUNT(a.id) AS total_marked
                FROM attendance_sessions sess
                LEFT JOIN attendance a ON a.attendance_session_id = sess.id
                WHERE sess.session_date BETWEEN %s AND %s
            """
            params = [start_date, end_date]
            if class_name:
                query += " AND sess.class_name = %s"
                params.append(class_name)
            if status:
                query += " AND sess.status = %s"
                params.append(status)
            query += """
                GROUP BY sess.id
                ORDER BY sess.session_date DESC, sess.start_time DESC
            """
            self.cursor.execute(query, tuple(params))
            result = self.cursor.fetchall()
            self.disconnect()
            return result
        except Exception as exc:
            print(f"Error generating session report: {exc}")
            self.disconnect()
            return None

    # Utility
    def get_total_students_count(self):
        try:
            self.connect()
            self.cursor.execute("SELECT COUNT(*) AS count FROM students WHERE active = TRUE")
            result = self.cursor.fetchone()
            self.disconnect()
            return result["count"] if result else 0
        except Exception as exc:
            print(f"Error getting student count: {exc}")
            self.disconnect()
            return 0

    def get_distinct_classes(self):
        try:
            self.connect()
            self.cursor.execute(
                """
                SELECT DISTINCT class
                FROM students
                WHERE class IS NOT NULL AND class <> ''
                ORDER BY class
                """
            )
            result = self.cursor.fetchall()
            self.disconnect()
            return [row["class"] for row in result]
        except Exception as exc:
            print(f"Error getting distinct classes: {exc}")
            self.disconnect()
            return []

    def clear_today_attendance(self, date_obj):
        try:
            self.connect()
            self.cursor.execute("DELETE FROM attendance WHERE date = %s", (date_obj,))
            self.conn.commit()
            self.disconnect()
            return True
        except Exception as exc:
            print(f"Error clearing attendance: {exc}")
            self.disconnect()
            return False

    def test_connection(self):
        try:
            if self.connect():
                self.disconnect()
                return True
            return False
        except Exception as exc:
            print(f"Connection test failed: {exc}")
            return False


def test_database():
    print("Testing database")
    print("=" * 40)

    db = Database()
    if not db.test_connection():
        print("Connection failed")
        return

    print("Connection successful")
    students = db.get_all_students() or []
    print(f"Students found: {len(students)}")

    if students:
        today = date.today()
        now = datetime.now().strftime("%H:%M:%S")
        result = db.mark_attendance(students[0]["id"], today, now, "Present")
        print(f"Attendance mark result: {result}")


if __name__ == "__main__":
    test_database()
