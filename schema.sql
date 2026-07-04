-- Open pgAdmin or psql
CREATE DATABASE attendance_system;

-- Connect to database and create tables
\c attendance_system;

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(200) NOT NULL,
    email VARCHAR(200) UNIQUE NOT NULL,
    name VARCHAR(200) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('admin', 'teacher', 'student')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE students (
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
);

CREATE TABLE attendance_sessions (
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
);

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

ALTER TABLE attendance_sessions
ADD CONSTRAINT attendance_sessions_timetable_slot_id_fkey
FOREIGN KEY (timetable_slot_id)
REFERENCES timetable_slots(id)
ON DELETE SET NULL;

CREATE TABLE attendance (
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
);

CREATE UNIQUE INDEX attendance_unique_session_idx
ON attendance (student_id, attendance_session_id)
WHERE attendance_session_id IS NOT NULL;

CREATE UNIQUE INDEX attendance_unique_daily_idx
ON attendance (student_id, date)
WHERE attendance_session_id IS NULL;

CREATE UNIQUE INDEX timetable_slots_unique_idx
ON timetable_slots (class_name, day_of_week, start_time, subject_name);

CREATE UNIQUE INDEX attendance_sessions_unique_schedule_idx
ON attendance_sessions (class_name, session_date, start_time, subject_name);

-- Insert default admin
INSERT INTO users (username, password, email, name, role)
VALUES ('admin', 'admin123', 'admin@school.com', 'Administrator', 'admin');
-- Note: The app setup hashes this password properly.
