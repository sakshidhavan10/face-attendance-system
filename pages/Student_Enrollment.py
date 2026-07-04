import streamlit as st
from database import Database
from face_recognition import FaceRecognition
import cv2
import pandas as pd
import os
import pickle
import time

st.set_page_config(page_title="VisionMark | Student Enrollment", page_icon="👁️", layout="wide")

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
    .student-card {
        background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
        border: 1px solid rgba(102, 126, 234, 0.2);
        border-radius: 16px;
        padding: 1rem;
        margin-bottom: 0.75rem;
    }
    .delete-btn {
        background: rgba(245, 101, 101, 0.1) !important;
        border: 1px solid rgba(245, 101, 101, 0.3) !important;
        color: #f56565 !important;
    }
    .warning-box {
        background: rgba(245, 101, 101, 0.1);
        border: 1px solid rgba(245, 101, 101, 0.3);
        border-radius: 16px;
        padding: 1.5rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

db = Database()
face_rec = FaceRecognition()

st.title("👤 Student Enrollment Management")
st.markdown("<p style='color: #a0aec0; margin-bottom: 2rem;'>Enroll new students or manage existing ones</p>", unsafe_allow_html=True)

# Tabs for different operations
tab1, tab2, tab3 = st.tabs(["📝 Enroll New Student", "📋 Manage Students", "🗑️ Delete Students"])

# ==================== TAB 1: Enroll New Student ====================
with tab1:
    st.subheader("Enroll New Student")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        with st.form("enrollment_form"):
            name = st.text_input("Full Name*", placeholder="John Doe")
            roll_number = st.text_input("Roll Number*", placeholder="CS2024001")
            class_name = st.text_input("Class/Section*", placeholder="Computer Science - A")
            email = st.text_input("Email", placeholder="john.doe@example.com")
            
            st.markdown("---")
            st.subheader("Face Registration Settings")
            num_images = st.slider("Number of training images", 10, 30, 15, 
                                  help="More images = better accuracy but longer training time")
            
            submitted = st.form_submit_button("📸 Start Face Capture & Enroll", use_container_width=True)
    
    with col2:
        st.markdown("""
        <div class="student-card">
            <h4>📌 Enrollment Guidelines</h4>
            <ul style="color: #a0aec0; line-height: 1.8;">
                <li>Ensure good lighting on your face</li>
                <li>Remove glasses if possible</li>
                <li>Look directly at the camera</li>
                <li>Slowly turn head left and right</li>
                <li>Blink naturally during capture</li>
                <li>Keep a neutral expression</li>
            </ul>
        </div>
        """, unsafe_allow_html=True)
    
    if submitted:
        if not all([name, roll_number, class_name]):
            st.error("❌ Please fill all required fields (*)")
        else:
            # Check if roll number exists
            existing = db.get_student_by_roll(roll_number)
            if existing:
                st.error(f"❌ Student with roll number '{roll_number}' already exists!")
            else:
                # Add student to database first
                student_id = db.add_student(
                    name, roll_number, class_name, email, 
                    None, st.session_state['user_id']
                )
                
                if student_id:
                    st.success(f"✅ Student {name} added! Now capturing face images...")
                    
                    # Capture face images
                    with st.spinner("📸 Capturing face images... Please look at the camera"):
                        success, face_samples = face_rec.capture_faces(student_id, num_images)
                    
                    if success and face_samples:
                        # Train model
                        with st.spinner("🧠 Training face recognition model..."):
                            train_success = face_rec.train_model(student_id, face_samples)
                        
                        if train_success:
                            st.success(f"🎉 Student {name} enrolled successfully with face recognition!")
                            st.balloons()
                            
                            # Show sample images
                            st.subheader("📸 Captured Face Samples")
                            cols = st.columns(5)
                            for i, face in enumerate(face_samples[:5]):
                                with cols[i]:
                                    st.image(face, width=100, caption=f"Sample {i+1}", channels="GRAY")
                        else:
                            st.error("❌ Face training failed. Please try again.")
                    else:
                        st.error("❌ Face capture failed. Ensure good lighting and try again.")
                        # Don't delete the student, just note that training failed
                        st.warning("⚠️ Student added but face recognition not trained. Please re-enroll.")
                else:
                    st.error("❌ Failed to add student to database.")

# ==================== TAB 2: Manage Students ====================
with tab2:
    st.subheader("Currently Enrolled Students")
    
    students = db.get_all_students()
    
    if students:
        # Convert to DataFrame for display
        df = pd.DataFrame(students)
        
        # Add face encoding status
        df['Face Registered'] = df['face_encoding'].apply(lambda x: '✅ Yes' if x else '❌ No')
        
        # Select columns to display
        display_df = df[['id', 'name', 'roll_number', 'class', 'email', 'Face Registered', 'enrolled_date']]
        display_df.columns = ['ID', 'Name', 'Roll Number', 'Class', 'Email', 'Face Data', 'Enrolled Date']
        
        st.dataframe(display_df, use_container_width=True, hide_index=True)
        
        # Statistics
        st.markdown("---")
        st.subheader("📊 Enrollment Statistics")
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Students", len(students))
        with col2:
            face_registered = sum(1 for s in students if s['face_encoding'])
            st.metric("Face Registered", face_registered)
        with col3:
            pending = len(students) - face_registered
            st.metric("Pending Face Data", pending)
        with col4:
            classes = len(set(s['class'] for s in students))
            st.metric("Classes", classes)
    else:
        st.info("No students enrolled yet. Go to 'Enroll New Student' tab to add students.")

# ==================== SIMPLE DELETE TAB ====================
with tab3:
    st.subheader("🗑️ Delete Students")
    st.warning("⚠️ This action cannot be undone!")
    
    students = db.get_all_students()
    
    if not students:
        st.info("No students enrolled yet.")
    else:
        # Simple dropdown
        student_dict = {f"{s['name']} - {s['roll_number']}": s['id'] for s in students}
        selected_student = st.selectbox("Select student to delete:", list(student_dict.keys()))
        
        if selected_student:
            student_id = student_dict[selected_student]
            
            if st.button("🗑️ Delete This Student", type="primary"):
                try:
                    # Direct database operations
                    db.connect()
                    
                    # Delete attendance first
                    db.cursor.execute("DELETE FROM attendance WHERE student_id = %s", (student_id,))
                    att_count = db.cursor.rowcount
                    
                    # Delete student
                    db.cursor.execute("DELETE FROM students WHERE id = %s", (student_id,))
                    
                    db.conn.commit()
                    db.disconnect()
                    
                    st.success(f"✅ Student deleted! ({att_count} attendance records removed)")
                    st.balloons()
                    time.sleep(1.5)
                    st.rerun()
                    
                except Exception as e:
                    st.error(f"Error: {str(e)}")
                    try:
                        db.conn.rollback()
                    except:
                        pass
                    db.disconnect()