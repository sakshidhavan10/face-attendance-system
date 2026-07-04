import streamlit as st
import cv2
import numpy as np
from datetime import datetime, date
import time
import pandas as pd
import os

# Page configuration
st.set_page_config(
    page_title="VisionMark | Take Attendance",
    page_icon="👁️",
    layout="wide"
)

# Check authentication
if not st.session_state.get('authentication_status'):
    st.error("Please login first!")
    st.stop()

if st.session_state.get('role') not in ['admin', 'teacher']:
    st.error("You don't have permission to access this page!")
    st.stop()

# Custom CSS
st.markdown("""
<style>
    .attendance-card {
        background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
        border: 1px solid rgba(102, 126, 234, 0.2);
        border-radius: 20px;
        padding: 1rem;
        margin-bottom: 0.5rem;
    }
    .success-badge {
        background: rgba(72, 187, 120, 0.2);
        color: #48bb78;
        padding: 0.25rem 1rem;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
    }
    .marked-student {
        background: rgba(72, 187, 120, 0.15);
        border-left: 3px solid #48bb78;
        padding: 0.5rem;
        border-radius: 8px;
        margin-bottom: 0.25rem;
    }
</style>
""", unsafe_allow_html=True)

# Import database and face recognition
from database import Database
from face_recognition import FaceRecognition

# Initialize
db = Database()
face_rec = FaceRecognition()

st.title("📸 Take Attendance")
st.markdown("<p style='color: #a0aec0; margin-bottom: 2rem;'>Real-time face recognition attendance marking</p>", unsafe_allow_html=True)

# Initialize session state
if 'marked_students' not in st.session_state:
    st.session_state.marked_students = {}  # Store student_id: student_info
if 'recognition_active' not in st.session_state:
    st.session_state.recognition_active = False
if 'last_mark_time' not in st.session_state:
    st.session_state.last_mark_time = {}

# Load trained model
model_loaded = face_rec.load_model()

if not model_loaded:
    st.warning("⚠️ No trained model found! Please enroll students first.")
    if st.button("Go to Enrollment"):
        st.switch_page("pages/enrollment.py")
    st.stop()

# Get today's already marked students from database
today = date.today()
existing_attendance = db.get_today_attendance(today)
already_marked_ids = set()
if existing_attendance:
    for record in existing_attendance:
        already_marked_ids.add(record['student_id'])
        # Also add to session state
        if record['student_id'] not in st.session_state.marked_students:
            st.session_state.marked_students[record['student_id']] = {
                'name': record['name'],
                'roll_number': record['roll_number'],
                'time': record['time']
            }

# Create layout
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("📹 Camera Feed")
    
    # Control buttons
    c1, c2, c3 = st.columns(3)
    with c1:
        if not st.session_state.recognition_active:
            if st.button("🎥 Start Recognition", type="primary", use_container_width=True):
                st.session_state.recognition_active = True
                st.rerun()
    with c2:
        if st.session_state.recognition_active:
            if st.button("⏹️ Stop", type="secondary", use_container_width=True):
                st.session_state.recognition_active = False
                st.rerun()
    with c3:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()
    
    # Camera placeholder
    camera_placeholder = st.empty()
    info_placeholder = st.empty()
    
    if st.session_state.recognition_active:
        # Start webcam
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            st.error("❌ Could not access webcam!")
            st.stop()
        
        st.info("📷 Camera active. Recognizing faces...")
        
        try:
            while st.session_state.recognition_active:
                ret, frame = cap.read()
                if not ret:
                    st.error("Failed to capture frame")
                    break
                
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = face_rec.face_cascade.detectMultiScale(gray, 1.3, 5)
                
                current_time = datetime.now()
                
                for (x, y, w, h) in faces:
                    face_roi = gray[y:y+h, x:x+w]
                    face_roi = cv2.resize(face_roi, (200, 200))
                    
                    student_id, confidence = face_rec.recognize_face(face_roi)
                    
                    if student_id and confidence < 80:
                        student = db.get_student(student_id)
                        
                        if student:
                            student_name = student['name']
                            roll_number = student['roll_number']
                            attendance_just_marked = False
                            
                            # Check if NOT already marked (both in DB and session)
                            if student_id not in already_marked_ids and student_id not in st.session_state.marked_students:
                                
                                # Check cooldown (3 seconds between attempts)
                                last_time = st.session_state.last_mark_time.get(student_id, 0)
                                if isinstance(last_time, datetime):
                                    time_diff = (current_time - last_time).total_seconds()
                                else:
                                    time_diff = 999
                                
                                if time_diff > 3:
                                    # MARK ATTENDANCE IN DATABASE
                                    time_str = current_time.strftime("%H:%M:%S")
                                    
                                    print(f"🎯 Attempting to mark: {student_name} ({student_id}) at {time_str}")
                                    
                                    result = db.mark_attendance(student_id, today, time_str, 'Present')
                                    
                                    if result.get('success'):
                                        # Add to marked sets
                                        already_marked_ids.add(student_id)
                                        st.session_state.marked_students[student_id] = {
                                            'name': student_name,
                                            'roll_number': roll_number,
                                            'time': time_str
                                        }
                                        st.session_state.last_mark_time[student_id] = current_time
                                        attendance_just_marked = True
                                        
                                        # Show success in camera feed
                                        info_placeholder.success(f"✅ MARKED: {student_name} ({roll_number}) at {time_str}")
                                        print(f"✅ Successfully marked: {student_name}")
                                    else:
                                        print(f"❌ Failed to mark: {student_name}")
                                
                            # Determine label color
                            if (student_id in already_marked_ids or student_id in st.session_state.marked_students) and not attendance_just_marked:
                                info_placeholder.info("attendance marked already")
                                label = f"{student_name} ✓"
                                color = (0, 255, 0)  # Green for already marked
                            else:
                                label = f"{student_name}"
                                color = (0, 255, 255)  # Yellow for recognized but not marked yet
                        else:
                            label = f"ID: {student_id}"
                            color = (0, 255, 0)
                    else:
                        label = "face not recognised"
                        color = (0, 0, 255)
                        info_placeholder.warning("face not recognised")
                    
                    # Draw rectangle and label
                    cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                    cv2.putText(frame, label, (x, y-10), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    
                    if student_id and confidence:
                        conf_text = f"{confidence:.1f}"
                        cv2.putText(frame, conf_text, (x, y+h+20), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                
                # Add overlay info
                marked_count = len(st.session_state.marked_students) + len(already_marked_ids - set(st.session_state.marked_students.keys()))
                cv2.putText(frame, f"Marked: {marked_count}", 
                           (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                cv2.putText(frame, f"Time: {current_time.strftime('%H:%M:%S')}", 
                           (10, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                
                # Display frame
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                camera_placeholder.image(frame_rgb, channels="RGB", use_container_width=True)
                
                time.sleep(0.1)
                
        except Exception as e:
            st.error(f"Error: {e}")
            import traceback
            st.code(traceback.format_exc())
        finally:
            cap.release()
            cv2.destroyAllWindows()
            camera_placeholder.empty()
    else:
        camera_placeholder.info("Click 'Start Recognition' to begin attendance marking")

with col2:
    st.subheader("📋 Marked Attendance")
    st.markdown(f"**Date:** {today.strftime('%B %d, %Y')}")
    
    # Refresh from database
    if st.button("🔄 Refresh List", use_container_width=True):
        # Reload from database
        existing_attendance = db.get_today_attendance(today)
        if existing_attendance:
            already_marked_ids.clear()
            for record in existing_attendance:
                already_marked_ids.add(record['student_id'])
                st.session_state.marked_students[record['student_id']] = {
                    'name': record['name'],
                    'roll_number': record['roll_number'],
                    'time': record['time']
                }
        st.rerun()
    
    # Display marked students
    all_marked = list(st.session_state.marked_students.values())
    
    if all_marked:
        st.success(f"✅ {len(all_marked)} students marked present")
        
        for student_data in all_marked:
            st.markdown(f"""
            <div class="marked-student">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div>
                        <strong style="color: white;">{student_data['name']}</strong><br>
                        <span style="color: #a0aec0; font-size: 0.85rem;">{student_data['roll_number']}</span>
                    </div>
                    <div style="text-align: right;">
                        <span class="success-badge">✓ {student_data['time']}</span>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        
        # Export option
        if st.button("📥 Export to CSV", use_container_width=True):
            df = pd.DataFrame(all_marked)
            csv = df.to_csv(index=False)
            st.download_button(
                label="Download CSV",
                data=csv,
                file_name=f"attendance_{today}.csv",
                mime="text/csv"
            )
    else:
        st.info("No students marked yet today")

# Bottom section - All Students Status
st.markdown("---")
st.subheader("👥 All Students")

students = db.get_all_students()
if students:
    marked_ids = set(st.session_state.marked_students.keys()) | already_marked_ids
    
    cols = st.columns(4)
    for i, student in enumerate(students):
        with cols[i % 4]:
            is_present = student['id'] in marked_ids
            status_color = "#48bb78" if is_present else "#718096"
            status_text = "✓ Present" if is_present else "○ Absent"
            
            st.markdown(f"""
            <div style="padding: 0.75rem; background: rgba(255, 255, 255, 0.03); 
                        border-radius: 12px; margin-bottom: 0.5rem;
                        border-left: 3px solid {status_color};">
                <strong style="color: white;">{student['name']}</strong><br>
                <span style="color: #a0aec0; font-size: 0.8rem;">{student['roll_number']}</span><br>
                <span style="color: {status_color}; font-size: 0.8rem;">{status_text}</span>
            </div>
            """, unsafe_allow_html=True)
else:
    st.info("No students enrolled yet")

# Debug section (collapsible)
with st.expander("🔍 Debug Info", expanded=False):
    st.write("Session State Marked Students:", list(st.session_state.marked_students.keys()))
    st.write("Already Marked IDs:", list(already_marked_ids))
    
    if st.button("Test Direct Database Mark"):
        students = db.get_all_students()
        if students:
            test_student = students[0]
            result = db.mark_attendance(test_student['id'], today, datetime.now().strftime("%H:%M:%S"))
            if result.get('success'):
                st.success(f"Test successful! Marked {test_student['name']}")
            elif result.get('status') == 'already_marked':
                st.info("attendance marked already")
            else:
                st.error("Test failed! Check database connection.")
