import csv
import io
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.wrappers import Response

from config import SECRET_KEY, TRAINING_IMAGES_COUNT, WEB_HOST, WEB_PORT
from database import Database
from face_service import FaceRecognitionService

app = Flask(__name__)
app.secret_key = SECRET_KEY

db = Database()
face_service = FaceRecognitionService()
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def serialize_attendance_rows(rows):
    serialized = []
    for row in rows:
        row_time = row.get("time")
        row_date = row.get("date")
        serialized.append(
            {
                "id": row.get("id"),
                "student_id": row.get("student_id"),
                "attendance_session_id": row.get("attendance_session_id"),
                "name": row.get("name"),
                "roll_number": row.get("roll_number"),
                "class": row.get("class"),
                "date": row_date.isoformat() if row_date else "",
                "time": row_time.strftime("%H:%M:%S") if hasattr(row_time, "strftime") else str(row_time or ""),
                "status": row.get("status"),
                "session_name": row.get("session_name"),
                "subject_name": row.get("subject_name"),
                "teacher_name": row.get("teacher_name"),
                "method": row.get("method"),
                "notes": row.get("notes"),
            }
        )
    return serialized


def serialize_session_summary(summary):
    if not summary:
        return None

    session_record = summary.get("session") or {}
    start_time = session_record.get("start_time")
    late_after = session_record.get("late_after")
    end_time = session_record.get("end_time")
    session_date = session_record.get("session_date")
    closed_at = session_record.get("closed_at")
    created_at = session_record.get("created_at")

    return {
        "session": {
            "id": session_record.get("id"),
            "session_name": session_record.get("session_name"),
            "class_name": session_record.get("class_name"),
            "subject_name": session_record.get("subject_name"),
            "teacher_name": session_record.get("teacher_name"),
            "session_date": session_date.isoformat() if hasattr(session_date, "isoformat") else session_date,
            "start_time": start_time.strftime("%H:%M:%S") if hasattr(start_time, "strftime") else str(start_time or ""),
            "late_after": late_after.strftime("%H:%M:%S") if hasattr(late_after, "strftime") else str(late_after or ""),
            "end_time": end_time.strftime("%H:%M:%S") if hasattr(end_time, "strftime") else str(end_time or ""),
            "status": session_record.get("status"),
            "closed_at": closed_at.isoformat() if hasattr(closed_at, "isoformat") else str(closed_at or ""),
            "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at or ""),
            "present_count": session_record.get("present_count", 0),
            "late_count": session_record.get("late_count", 0),
            "absent_count": session_record.get("absent_count", 0),
            "total_marked": session_record.get("total_marked", 0),
        },
        "total_students": summary.get("total_students", 0),
        "present_count": summary.get("present_count", 0),
        "late_count": summary.get("late_count", 0),
        "absent_count": summary.get("absent_count", 0),
        "attended_count": summary.get("attended_count", 0),
        "attendance_rate": summary.get("attendance_rate", 0),
    }


def current_user():
    if not session.get("authentication_status"):
        return None
    return {
        "id": session.get("user_id"),
        "name": session.get("name"),
        "username": session.get("username"),
        "role": session.get("role"),
    }


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["role"] not in roles:
                flash("You do not have permission to access that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)

        return wrapped_view

    return decorator


def resolve_attendance_status(session_record, current_time):
    if not session_record:
        return "Present"

    late_after = session_record.get("late_after")
    if late_after and current_time.time() > late_after:
        return "Late"
    return "Present"


def serialize_timetable_slots(slots):
    serialized = []
    for slot in slots:
        start_time = slot.get("start_time")
        end_time = slot.get("end_time")
        late_after = slot.get("late_after")
        serialized.append(
            {
                "id": slot.get("id"),
                "class_name": slot.get("class_name"),
                "subject_name": slot.get("subject_name"),
                "teacher_name": slot.get("teacher_name"),
                "room_name": slot.get("room_name"),
                "day_of_week": slot.get("day_of_week"),
                "day_name": WEEKDAY_NAMES[slot.get("day_of_week", 0)] if slot.get("day_of_week") is not None else "",
                "start_time": start_time.strftime("%H:%M:%S") if hasattr(start_time, "strftime") else str(start_time or ""),
                "end_time": end_time.strftime("%H:%M:%S") if hasattr(end_time, "strftime") else str(end_time or ""),
                "late_after": late_after.strftime("%H:%M:%S") if hasattr(late_after, "strftime") else str(late_after or ""),
                "active": slot.get("active", True),
            }
        )
    return serialized


@app.context_processor
def inject_globals():
    return {
        "current_user": current_user(),
        "training_images_count": TRAINING_IMAGES_COUNT,
        "today": date.today(),
        "weekday_names": WEEKDAY_NAMES,
    }


@app.route("/")
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter your username and password.", "error")
            return render_template("login.html")

        if not db.verify_password(username, password):
            flash("Invalid credentials.", "error")
            return render_template("login.html")

        user = db.get_user(username)
        if not user:
            flash("User account not found.", "error")
            return render_template("login.html")

        session["authentication_status"] = True
        session["username"] = user["username"]
        session["name"] = user["name"]
        session["role"] = user["role"]
        session["user_id"] = user["id"]
        flash("Welcome back.", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/signup", methods=["POST"])
def signup():
    name = request.form.get("name", "").strip()
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not all([name, username, email, password, confirm_password]):
        flash("All sign-up fields are required.", "error")
    elif password != confirm_password:
        flash("Passwords do not match.", "error")
    elif len(password) < 6:
        flash("Password must be at least 6 characters.", "error")
    elif db.get_user(username):
        flash("Username already exists.", "error")
    elif db.create_user(username, password, email, name, "student"):
        flash("Account created successfully. Please log in.", "success")
    else:
        flash("Could not create account.", "error")

    return redirect(url_for("login"))


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    students = db.get_all_students(active_only=True) or []
    today_attendance = db.get_today_attendance(date.today()) or []
    today_sessions = db.get_sessions(session_date=date.today()) or []
    timetable_today = db.get_timetable_slots_for_date(date.today(), active_only=True) or []
    total_students = len(students)
    attended_today = len([row for row in today_attendance if row["status"] in ("Present", "Late")])
    late_today = len([row for row in today_attendance if row["status"] == "Late"])
    open_sessions = len([row for row in today_sessions if row["status"] == "Open"])
    attendance_rate = round((attended_today / total_students) * 100, 1) if total_students else 0

    return render_template(
        "dashboard.html",
        total_students=total_students,
        present_today=attended_today,
        late_today=late_today,
        open_sessions=open_sessions,
        attendance_rate=attendance_rate,
        today_attendance=today_attendance[:8],
        today_sessions=today_sessions[:5],
        timetable_today=timetable_today[:5],
        training_status=face_service.get_training_status(),
    )


@app.route("/timetable")
@roles_required("admin", "teacher")
def timetable():
    selected_class = request.args.get("class_name", "").strip() or None
    selected_day = request.args.get("day_of_week", "").strip()
    day_of_week = int(selected_day) if selected_day.isdigit() else None
    slots = db.get_timetable_slots(class_name=selected_class, day_of_week=day_of_week) or []
    return render_template(
        "timetable.html",
        classes=db.get_distinct_classes(),
        slots=slots,
        filters={"class_name": selected_class or "", "day_of_week": selected_day},
    )


@app.post("/timetable")
@roles_required("admin", "teacher")
def create_timetable_slot():
    class_name = request.form.get("class_name", "").strip()
    subject_name = request.form.get("subject_name", "").strip()
    teacher_name = request.form.get("teacher_name", "").strip() or session.get("name", "Teacher")
    room_name = request.form.get("room_name", "").strip() or None
    day_of_week = request.form.get("day_of_week", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    late_after_time = request.form.get("late_after_time", "").strip() or None

    if not all([class_name, subject_name, teacher_name, day_of_week, start_time, end_time]):
        flash("Class, subject, teacher, weekday, start time, and end time are required.", "error")
        return redirect(url_for("timetable"))

    try:
        day_of_week = int(day_of_week)
    except ValueError:
        flash("Invalid weekday selected.", "error")
        return redirect(url_for("timetable"))

    slot_id = db.create_timetable_slot(
        class_name,
        subject_name,
        teacher_name,
        day_of_week,
        start_time,
        end_time,
        late_after_time=late_after_time,
        room_name=room_name,
        created_by=session.get("user_id"),
    )
    if slot_id:
        flash("Timetable slot created.", "success")
    else:
        flash("Could not create timetable slot. It may already exist.", "error")
    return redirect(url_for("timetable", class_name=class_name, day_of_week=day_of_week))


@app.post("/timetable/<int:slot_id>/delete")
@roles_required("admin", "teacher")
def delete_timetable_slot(slot_id):
    success, slot_name = db.delete_timetable_slot(slot_id)
    if success:
        flash(f"Removed timetable slot {slot_name}.", "success")
    else:
        flash("Could not delete timetable slot.", "error")
    return redirect(url_for("timetable"))


@app.route("/students")
@roles_required("admin", "teacher")
def students():
    return render_template(
        "students.html",
        students=db.get_all_students() or [],
        classes=db.get_distinct_classes(),
    )


@app.route("/api/students/enroll", methods=["POST"])
@roles_required("admin", "teacher")
def api_enroll_student():
    payload = request.get_json(silent=True) or {}

    name = (payload.get("name") or "").strip()
    roll_number = (payload.get("roll_number") or "").strip()
    class_name = (payload.get("class_name") or "").strip()
    email = (payload.get("email") or "").strip()
    phone = (payload.get("phone") or "").strip()
    guardian_name = (payload.get("guardian_name") or "").strip()
    guardian_phone = (payload.get("guardian_phone") or "").strip()
    department = (payload.get("department") or "").strip()
    frames = payload.get("frames") or []

    if not all([name, roll_number, class_name]):
        return jsonify({"success": False, "message": "Name, roll number, and class are required."}), 400

    if db.get_student_by_roll(roll_number):
        return jsonify({"success": False, "message": "Roll number already exists."}), 400

    student_id = db.add_student(
        name,
        roll_number,
        class_name,
        email,
        None,
        session.get("user_id"),
        phone=phone or None,
        guardian_name=guardian_name or None,
        guardian_phone=guardian_phone or None,
        department=department or None,
    )
    if not student_id:
        return jsonify({"success": False, "message": "Could not add student."}), 500

    registration = face_service.register_student(student_id, frames, required_samples=TRAINING_IMAGES_COUNT)
    if not registration["success"]:
        db.delete_student(student_id)
        return jsonify(registration), 400

    db.update_student_face_encoding(student_id, registration["metadata"])
    return jsonify(
        {
            "success": True,
            "message": f"{name} enrolled successfully.",
            "student_id": student_id,
            "sample_count": registration["sample_count"],
        }
    )


@app.post("/students/<int:student_id>/delete")
@roles_required("admin", "teacher")
def delete_student(student_id):
    success, student_name = db.delete_student(student_id)
    if success:
        face_service.remove_student(student_id)
        flash(f"{student_name} was deleted.", "success")
    else:
        flash("Could not delete the selected student.", "error")
    return redirect(url_for("students"))


@app.route("/attendance")
@roles_required("admin", "teacher")
def attendance():
    sessions_today = db.get_sessions(session_date=date.today()) or []
    timetable_slots_today = db.get_timetable_slots_for_date(date.today(), active_only=True) or []
    selected_session = None
    requested_session_id = request.args.get("session_id", "").strip()

    if requested_session_id.isdigit():
        selected_session = db.get_session(int(requested_session_id))
    elif sessions_today:
        selected_session = next((item for item in sessions_today if item["status"] == "Open"), sessions_today[0])

    session_summary = db.get_session_summary(selected_session["id"]) if selected_session else None
    attendance_rows = (
        db.get_today_attendance(selected_session["session_date"], selected_session["id"])
        if selected_session
        else db.get_today_attendance(date.today())
    ) or []

    return render_template(
        "attendance.html",
        today_attendance=attendance_rows,
        training_status=face_service.get_training_status(),
        classes=db.get_distinct_classes(),
        sessions_today=sessions_today,
        timetable_slots_today=timetable_slots_today,
        current_session=selected_session,
        session_summary=session_summary,
    )


@app.post("/attendance/sessions")
@roles_required("admin", "teacher")
def create_attendance_session():
    class_name = request.form.get("class_name", "").strip()
    subject_name = request.form.get("subject_name", "").strip()
    session_name = request.form.get("session_name", "").strip()
    teacher_name = request.form.get("teacher_name", "").strip() or session.get("name", "Teacher")
    session_date_str = request.form.get("session_date", date.today().isoformat())
    start_time = request.form.get("start_time", "").strip()
    late_after_time = request.form.get("late_after_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    room_name = request.form.get("room_name", "").strip() or None

    if not all([class_name, subject_name, session_date_str, start_time]):
        flash("Class, subject, session date, and start time are required.", "error")
        return redirect(url_for("attendance"))

    session_date = datetime.strptime(session_date_str, "%Y-%m-%d").date()
    final_session_name = session_name or f"{subject_name} - {class_name}"

    session_id = db.create_attendance_session(
        final_session_name,
        class_name,
        subject_name,
        teacher_name,
        session_date,
        start_time,
        late_after_time or None,
        session.get("user_id"),
        end_time=end_time or None,
        room_name=room_name,
    )
    if session_id:
        flash("Attendance session created.", "success")
        return redirect(url_for("attendance", session_id=session_id))

    flash("Could not create attendance session.", "error")
    return redirect(url_for("attendance"))


@app.post("/attendance/sessions/from-timetable")
@roles_required("admin", "teacher")
def create_session_from_timetable():
    slot_id = request.form.get("slot_id", "").strip()
    session_date_str = request.form.get("session_date", date.today().isoformat())

    if not slot_id.isdigit():
        flash("Choose a valid timetable slot.", "error")
        return redirect(url_for("attendance"))

    session_date = datetime.strptime(session_date_str, "%Y-%m-%d").date()
    result = db.create_session_from_timetable(int(slot_id), session_date, session.get("user_id"), session.get("name"))
    if result["success"] and result.get("session_id"):
        flash(result["message"], "success")
        return redirect(url_for("attendance", session_id=result["session_id"]))

    flash(result["message"], "error")
    return redirect(url_for("attendance"))


@app.post("/attendance/sessions/<int:session_id>/close")
@roles_required("admin", "teacher")
def close_attendance_session(session_id):
    result = db.close_attendance_session(session_id, marked_by=session.get("name", "System"))
    if result["success"]:
        flash(f"Session closed. {result['absent_marked']} absent student(s) marked automatically.", "success")
    else:
        flash(result["message"], "error")
    return redirect(url_for("attendance", session_id=session_id))


@app.route("/api/attendance/recognize", methods=["POST"])
@roles_required("admin", "teacher")
def api_recognize_attendance():
    payload = request.get_json(silent=True) or {}
    frame = payload.get("frame")
    session_id = payload.get("session_id")

    if not frame:
        return jsonify({"success": False, "message": "Missing frame payload."}), 400
    if not session_id:
        return jsonify({"success": False, "message": "Select an attendance session before scanning."}), 400

    try:
        session_id = int(session_id)
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Invalid attendance session."}), 400

    session_record = db.get_session(session_id)
    if not session_record:
        return jsonify({"success": False, "message": "Attendance session not found."}), 404
    if session_record["status"] != "Open":
        return jsonify({"success": False, "message": "Attendance session is closed."}), 400

    detections = face_service.recognize_frame(frame)
    marked = []
    events = []
    status_message = "Scanning faces..."
    attendance_rows = db.get_today_attendance(session_record["session_date"], session_id) or []

    for detection in detections:
        student_id = detection.get("student_id")
        warning_message = detection.get("warning") or ""
        if not detection.get("matched") or not student_id:
            detection["label"] = detection.get("reason") or "face not recognised"
            detection["attendance_status"] = "not_recognised"
            events.append({"type": "not_recognised", "message": detection["label"]})
            continue

        student = db.get_student(student_id)
        if not student:
            detection["label"] = f"ID {student_id}"
            detection["attendance_status"] = "student_not_found"
            continue

        current_time = datetime.now()
        time_str = current_time.strftime("%H:%M:%S")
        attendance_status = resolve_attendance_status(session_record, current_time)

        detection["label"] = f"{student['name']} - {attendance_status}"
        result = db.mark_attendance(
            student_id,
            session_record["session_date"],
            time_str,
            attendance_status,
            session_id=session_id,
            marked_by=session.get("name", "System"),
            method="Face",
            notes=f"Recognized for {session_record['session_name']}",
        )
        detection["attendance_status"] = result.get("status")

        if result.get("success"):
            marked.append(
                {
                    "student_id": student_id,
                    "name": student["name"],
                    "roll_number": student["roll_number"],
                    "time": time_str,
                    "status": attendance_status,
                }
            )
            events.append(
                {
                    "type": "marked",
                    "message": f"{attendance_status} marked for {student['name']}",
                    "name": student["name"],
                    "roll_number": student["roll_number"],
                    "time": time_str,
                }
            )
            if warning_message:
                events.append(
                    {
                        "type": "warning",
                        "message": f"Attendance marked for {student['name']}, but {warning_message.lower()}",
                        "name": student["name"],
                        "roll_number": student["roll_number"],
                        "time": time_str,
                    }
                )
        elif result.get("status") == "already_marked":
            events.append({"type": "already_marked", "message": "attendance marked already"})
            if warning_message:
                events.append(
                    {
                        "type": "warning",
                        "message": f"{student['name']} was recognised, but {warning_message.lower()}",
                        "name": student["name"],
                        "roll_number": student["roll_number"],
                        "time": time_str,
                    }
                )
        elif result.get("status") == "class_mismatch":
            events.append({"type": "class_mismatch", "message": result.get("message")})
        else:
            events.append(
                {
                    "type": "error",
                    "message": result.get("message") or "Could not mark attendance.",
                }
            )

    if marked:
        status_message = f"Marked {len(marked)} student(s)"
        attendance_rows = db.get_today_attendance(session_record["session_date"], session_id) or []
    elif any(event["type"] == "already_marked" for event in events):
        status_message = "attendance marked already"
    elif any(event["type"] == "not_recognised" for event in events):
        status_message = "face not recognised"
    elif any(event["type"] == "class_mismatch" for event in events):
        status_message = next(
            (event["message"] for event in events if event["type"] == "class_mismatch"),
            "Student does not belong to this class session.",
        )
    elif any(event["type"] == "error" for event in events):
        status_message = next(
            (event["message"] for event in events if event["type"] == "error"),
            "Could not mark attendance.",
        )

    session_summary = db.get_session_summary(session_id)

    return jsonify(
        {
            "success": True,
            "detections": detections,
            "marked": marked,
            "events": events,
            "status_message": status_message,
            "today_attendance": serialize_attendance_rows(attendance_rows),
            "session_summary": serialize_session_summary(session_summary),
        }
    )


@app.route("/records")
@login_required
def records():
    students = db.get_all_students() or []
    classes = db.get_distinct_classes()

    selected_date = request.args.get("date") or date.today().isoformat()
    selected_student = request.args.get("student_id", "").strip()
    selected_class = request.args.get("class_name", "").strip()
    selected_session = request.args.get("session_id", "").strip()
    selected_status = request.args.get("status", "").strip()

    date_filter = datetime.strptime(selected_date, "%Y-%m-%d").date()
    student_id = int(selected_student) if selected_student.isdigit() else None
    session_id = int(selected_session) if selected_session.isdigit() else None
    class_name = selected_class or None
    status = selected_status or None

    attendance = db.get_filtered_attendance(date_filter, student_id, class_name, session_id, status) or []
    session_options = db.get_sessions(session_date=date_filter, class_name=class_name) or []
    total_students = len(db.get_students_by_class(class_name, active_only=True)) if class_name else len(db.get_all_students(active_only=True) or [])
    attended_count = len([item for item in attendance if item["status"] in ("Present", "Late")])
    late_count = len([item for item in attendance if item["status"] == "Late"])
    absent_count = len([item for item in attendance if item["status"] == "Absent"])
    attendance_rate = round((attended_count / total_students) * 100, 1) if total_students else 0

    return render_template(
        "records.html",
        students=students,
        classes=classes,
        sessions=session_options,
        attendance=attendance,
        filters={
            "date": selected_date,
            "student_id": selected_student,
            "class_name": selected_class,
            "session_id": selected_session,
            "status": selected_status,
        },
        total_present=attended_count,
        total_students=total_students,
        late_count=late_count,
        absent_count=absent_count,
        attendance_rate=attendance_rate,
    )


@app.post("/records/<int:attendance_id>/status")
@roles_required("admin", "teacher")
def update_attendance_status(attendance_id):
    status = request.form.get("status", "Present")
    if db.update_attendance_status(attendance_id, status):
        flash("Attendance status updated.", "success")
    else:
        flash("Could not update attendance status.", "error")
    return redirect(request.referrer or url_for("records"))


@app.route("/reports")
@roles_required("admin", "teacher")
def reports():
    today = date.today()
    report_type = request.args.get("type", "daily")
    report_data = []
    summary = {}

    if report_type == "monthly":
        month = int(request.args.get("month", today.month))
        year = int(request.args.get("year", today.year))
        start_date = date(year, month, 1)
        if month == 12:
            end_date = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = date(year, month + 1, 1) - timedelta(days=1)
        report_data = db.get_attendance_report(start_date, end_date) or []
        for item in report_data:
            total_sessions = item.get("total_sessions") or 0
            item["attendance_percentage"] = round((item["attended_sessions"] / total_sessions) * 100, 1) if total_sessions else 0
        summary = {"start_date": start_date, "end_date": end_date}
    elif report_type == "student":
        student_id = int(request.args.get("student_id", "0") or 0)
        if student_id:
            report_data = db.get_student_attendance(student_id) or []
            attended = len([item for item in report_data if item["status"] in ("Present", "Late")])
            total_records = len(report_data)
            summary = {
                "student_id": student_id,
                "present_days": attended,
                "total_days": total_records,
                "attendance_rate": round((attended / total_records) * 100, 1) if total_records else 0,
            }
    elif report_type == "class":
        class_name = request.args.get("class_name", "").strip()
        start_date = datetime.strptime(
            request.args.get("start_date", (today - timedelta(days=30)).isoformat()),
            "%Y-%m-%d",
        ).date()
        end_date = datetime.strptime(request.args.get("end_date", today.isoformat()), "%Y-%m-%d").date()
        if class_name:
            report_data = db.get_attendance_report(start_date, end_date, class_name) or []
            for item in report_data:
                total_sessions = item.get("total_sessions") or 0
                item["attendance_percentage"] = round((item["attended_sessions"] / total_sessions) * 100, 1) if total_sessions else 0
            summary = {"class_name": class_name, "start_date": start_date, "end_date": end_date}
    elif report_type == "session":
        start_date = datetime.strptime(
            request.args.get("start_date", (today - timedelta(days=7)).isoformat()),
            "%Y-%m-%d",
        ).date()
        end_date = datetime.strptime(request.args.get("end_date", today.isoformat()), "%Y-%m-%d").date()
        class_name = request.args.get("class_name", "").strip() or None
        status = request.args.get("session_status", "").strip() or None
        report_data = db.get_session_report(start_date, end_date, class_name, status) or []
        summary = {
            "total_sessions": len(report_data),
            "open_sessions": len([row for row in report_data if row["status"] == "Open"]),
            "closed_sessions": len([row for row in report_data if row["status"] == "Closed"]),
        }
    else:
        selected_date = datetime.strptime(request.args.get("date", today.isoformat()), "%Y-%m-%d").date()
        report_data = db.get_today_attendance(selected_date) or []
        summary = {
            "date": selected_date,
            "present_count": len([item for item in report_data if item["status"] == "Present"]),
            "late_count": len([item for item in report_data if item["status"] == "Late"]),
            "absent_count": len([item for item in report_data if item["status"] == "Absent"]),
            "total_count": len(report_data),
        }

    return render_template(
        "reports.html",
        report_type=report_type,
        report_data=report_data,
        summary=summary,
        students=db.get_all_students() or [],
        classes=db.get_distinct_classes(),
        current_year=today.year,
    )


@app.route("/users", methods=["GET", "POST"])
@roles_required("admin")
def users():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")

        if not all([name, username, email, password]):
            flash("All fields are required.", "error")
        elif db.create_user(username, password, email, name, role):
            flash(f"{username} created successfully.", "success")
        else:
            flash("Could not create user.", "error")

        return redirect(url_for("users"))

    return render_template("users.html", users=db.get_all_users() or [])


@app.post("/users/<int:user_id>/delete")
@roles_required("admin")
def delete_user(user_id):
    if session.get("user_id") == user_id:
        flash("You cannot delete your own active account.", "error")
    elif db.delete_user(user_id):
        flash("User deleted successfully.", "success")
    else:
        flash("Could not delete user.", "error")
    return redirect(url_for("users"))


@app.route("/export/attendance.csv")
@login_required
def export_attendance_csv():
    selected_date = request.args.get("date") or date.today().isoformat()
    selected_student = request.args.get("student_id", "").strip()
    selected_class = request.args.get("class_name", "").strip()
    selected_session = request.args.get("session_id", "").strip()
    selected_status = request.args.get("status", "").strip()

    date_filter = datetime.strptime(selected_date, "%Y-%m-%d").date()
    student_id = int(selected_student) if selected_student.isdigit() else None
    session_id = int(selected_session) if selected_session.isdigit() else None
    attendance = db.get_filtered_attendance(
        date_filter,
        student_id,
        selected_class or None,
        session_id,
        selected_status or None,
    ) or []

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Name",
            "Roll Number",
            "Class",
            "Session",
            "Subject",
            "Teacher",
            "Date",
            "Time",
            "Status",
            "Method",
            "Notes",
        ]
    )
    for item in attendance:
        writer.writerow(
            [
                item["name"],
                item["roll_number"],
                item["class"],
                item.get("session_name"),
                item.get("subject_name"),
                item.get("teacher_name"),
                item["date"],
                item["time"],
                item["status"],
                item.get("method"),
                item.get("notes"),
            ]
        )

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=attendance_{selected_date}.csv"},
    )


if __name__ == "__main__":
    app.run(host=WEB_HOST, port=WEB_PORT, debug=True)
