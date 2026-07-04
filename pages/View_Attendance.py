import streamlit as st
from utils.styles import get_global_css
from database import Database
import pandas as pd
from datetime import date, timedelta

st.set_page_config(page_title="View Attendance", page_icon="📋")
st.set_page_config(page_title="VisionMark", page_icon="👁️", layout="wide")
st.markdown(get_global_css(), unsafe_allow_html=True)

# Check authentication
if not st.session_state.get('authentication_status'):
    st.error("Please login first!")
    st.stop()

db = Database()

st.title("📋 View Attendance Records")

# Filters
col1, col2, col3 = st.columns(3)

with col1:
    date_filter = st.date_input("Select Date", date.today())

with col2:
    students = db.get_all_students()
    student_options = ["All Students"] + [s['name'] for s in students] if students else ["All Students"]
    selected_student = st.selectbox("Select Student", student_options)

with col3:
    class_options = ["All Classes"] + list(set([s['class'] for s in students])) if students else ["All Classes"]
    selected_class = st.selectbox("Select Class", class_options)

# Get attendance data
if selected_student != "All Students":
    # Get specific student's attendance
    student_id = next((s['id'] for s in students if s['name'] == selected_student), None)
    if student_id:
        attendance = db.get_student_attendance(student_id)
    else:
        attendance = []
elif selected_class != "All Classes":
    # Filter by class
    all_attendance = db.get_today_attendance(date_filter)
    attendance = [a for a in all_attendance if a.get('class') == selected_class]
else:
    # Get all attendance for the date
    attendance = db.get_today_attendance(date_filter)

# Display results
if attendance:
    df = pd.DataFrame(attendance)
    
    # Format the dataframe
    display_columns = ['name', 'roll_number', 'class', 'date', 'time', 'status']
    df_display = df[[col for col in display_columns if col in df.columns]]
    df_display.columns = ['Name', 'Roll Number', 'Class', 'Date', 'Time', 'Status']
    
    st.dataframe(df_display, use_container_width=True, hide_index=True)
    
    # Statistics
    st.subheader("Statistics")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        total_present = len(df)
        st.metric("Total Present", total_present)
    
    with col2:
        total_students = len(students) if students else 0
        st.metric("Total Students", total_students)
    
    with col3:
        attendance_rate = (total_present / total_students * 100) if total_students > 0 else 0
        st.metric("Attendance Rate", f"{attendance_rate:.1f}%")
    
    # Export option
    csv = df_display.to_csv(index=False)
    st.download_button(
        label="📥 Export to CSV",
        data=csv,
        file_name=f"attendance_{date_filter}.csv",
        mime="text/csv"
    )
else:
    st.info(f"No attendance records found for {date_filter}")

# Edit attendance (Admin/Teacher only)
if st.session_state.get('role') in ['admin', 'teacher'] and attendance:
    st.markdown("---")
    st.subheader("Edit Attendance")
    
    attendance_to_edit = st.selectbox(
        "Select record to edit",
        options=[f"{a['name']} - {a['time']}" for a in attendance],
        key="edit_select"
    )
    
    if attendance_to_edit:
        selected_record = attendance[
            [f"{a['name']} - {a['time']}" for a in attendance].index(attendance_to_edit)
        ]
        
        new_status = st.selectbox(
            "Update Status",
            options=['Present', 'Absent', 'Late', 'Excused'],
            index=['Present', 'Absent', 'Late', 'Excused'].index(selected_record['status'])
        )
        
        if st.button("Update Attendance"):
            success = db.update_attendance_status(selected_record['id'], new_status)
            if success:
                st.success("Attendance updated successfully!")
                st.rerun()
            else:
                st.error("Failed to update attendance")