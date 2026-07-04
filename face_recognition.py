import cv2
import numpy as np
import os
import pickle
from datetime import datetime
import streamlit as st

class FaceRecognition:
    def __init__(self):
        # Load face cascade
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        if not os.path.exists(cascade_path):
            st.error(f"Face cascade file not found at: {cascade_path}")
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        
        # Create LBPH recognizer
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        
        # Label mappings
        self.label_map = {}
        self.reverse_label_map = {}
        
        # Create models directory if it doesn't exist
        os.makedirs('models', exist_ok=True)
        
        # Try to load existing model
        self.load_model()
        
    def capture_faces(self, student_id, num_images=15):
        """Capture face images for training"""
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            st.error("Could not access webcam!")
            return False, []
        
        face_samples = []
        count = 0
        
        st.info(f"Capturing {num_images} face images. Please look at the camera...")
        progress_bar = st.progress(0)
        status_text = st.empty()
        frame_placeholder = st.empty()
        
        while count < num_images:
            ret, frame = cap.read()
            if not ret:
                st.error("Failed to capture frame")
                continue
                
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
            
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                face_roi = gray[y:y+h, x:x+w]
                face_roi = cv2.resize(face_roi, (200, 200))
                face_samples.append(face_roi)
                count += 1
                
                progress_bar.progress(min(count / num_images, 1.0))
                status_text.text(f"Captured {count}/{num_images} images")
                
                # Basic anti-spoofing reminder
                if count == 5:
                    status_text.text("Please blink your eyes...")
                elif count == 10:
                    status_text.text("Please smile...")
                
                break  # Only process one face per frame
            
            # Convert frame to RGB for Streamlit
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_placeholder.image(frame_rgb, channels="RGB")
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
        frame_placeholder.empty()
        progress_bar.empty()
        status_text.empty()
        
        if len(face_samples) >= num_images:
            return True, face_samples[:num_images]
        else:
            st.warning(f"Only captured {len(face_samples)} images. Need {num_images} images.")
            return False, []
    
    def train_model(self, student_id, face_samples):
        """Train the face recognizer"""
        try:
            if not face_samples:
                st.error("No face samples provided for training")
                return False
            
            # Convert samples to numpy array
            faces = np.array(face_samples)
            
            # Create labels array
            if student_id not in self.label_map:
                # Assign new label
                new_label = len(self.label_map)
                self.label_map[student_id] = new_label
                self.reverse_label_map[new_label] = student_id
            
            label = self.label_map[student_id]
            labels = np.array([label] * len(face_samples))
            
            st.info("Training model... This may take a moment.")
            
            # Train the recognizer
            if hasattr(self.recognizer, 'train') and len(self.label_map) == 1:
                # First student - train from scratch
                self.recognizer.train(faces, labels)
            else:
                # Update existing model
                self.recognizer.update(faces, labels)
            
            # Save model
            model_path = 'models/trained_model.yml'
            self.recognizer.write(model_path)
            
            # Save label map
            label_map_path = 'models/label_map.pkl'
            with open(label_map_path, 'wb') as f:
                pickle.dump(self.label_map, f)
            
            st.success(f"✅ Model trained successfully! Student ID: {student_id}")
            return True
            
        except Exception as e:
            st.error(f"Error training model: {str(e)}")
            # Print full error for debugging
            import traceback
            st.code(traceback.format_exc())
            return False
    
    def load_model(self):
        """Load trained model"""
        try:
            model_path = 'models/trained_model.yml'
            label_map_path = 'models/label_map.pkl'
            
            if os.path.exists(model_path) and os.path.exists(label_map_path):
                # Check if file is not empty
                if os.path.getsize(model_path) > 0:
                    self.recognizer.read(model_path)
                    
                    with open(label_map_path, 'rb') as f:
                        self.label_map = pickle.load(f)
                        self.reverse_label_map = {v: k for k, v in self.label_map.items()}
                    
                    st.success(f"✅ Model loaded! {len(self.label_map)} students trained.")
                    return True
                else:
                    st.warning("Model file is empty. Please train the model first.")
                    return False
            else:
                st.info("No trained model found. Please enroll students first.")
                return False
                
        except Exception as e:
            st.warning(f"No existing model found or error loading model: {e}")
            return False
    
    def recognize_face(self, face_image):
        """Recognize a single face"""
        try:
            if not hasattr(self.recognizer, 'predict'):
                return None, None
                
            label, confidence = self.recognizer.predict(face_image)
            
            # LBPH: lower confidence = better match
            # Typical threshold: < 70 is good, < 100 is acceptable
            if confidence < 80:  
                student_id = self.reverse_label_map.get(label)
                return student_id, confidence
        except Exception as e:
            pass
        return None, None
    
    def real_time_recognition(self, db, mark_attendance_callback=None):
        """Real-time face recognition from webcam"""
        cap = cv2.VideoCapture(0)
        
        if not cap.isOpened():
            st.error("Could not access webcam!")
            return set()
        
        if not self.label_map:
            st.error("No trained model found. Please enroll students first.")
            cap.release()
            return set()
        
        recognized_students = set()
        frame_placeholder = st.empty()
        status_placeholder = st.empty()
        stop_button = st.button("⏹️ Stop Recognition")
        
        # Get current date
        from datetime import date, datetime
        today = date.today()
        
        while not stop_button:
            ret, frame = cap.read()
            if not ret:
                st.error("Failed to capture frame")
                continue
            
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
            
            for (x, y, w, h) in faces:
                face_roi = gray[y:y+h, x:x+w]
                face_roi = cv2.resize(face_roi, (200, 200))
                
                student_id, confidence = self.recognize_face(face_roi)
                
                if student_id:
                    recognized_students.add(student_id)
                    
                    # Get student info
                    student = db.get_student(student_id)
                    if student:
                        label = f"{student['name']}"
                        
                        # Mark attendance if callback provided
                        if mark_attendance_callback:
                            current_time = datetime.now().strftime("%H:%M:%S")
                            mark_attendance_callback(student_id, today, current_time)
                    else:
                        label = f"ID: {student_id}"
                    
                    color = (0, 255, 0)  # Green for recognized
                else:
                    label = "Unknown"
                    color = (0, 0, 255)  # Red for unknown
                
                cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                cv2.putText(frame, label, (x, y-10), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                
                if student_id and confidence:
                    conf_text = f"Conf: {confidence:.1f}"
                    cv2.putText(frame, conf_text, (x, y+h+20), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            
            # Add info overlay
            cv2.putText(frame, f"Recognized: {len(recognized_students)}", 
                       (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(frame, f"Time: {datetime.now().strftime('%H:%M:%S')}", 
                       (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            
            # Convert frame to RGB for Streamlit
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frame_placeholder.image(frame_rgb, channels="RGB", use_container_width=True)
            
            if recognized_students:
                status_placeholder.success(f"✅ Recognized {len(recognized_students)} student(s)")
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
        frame_placeholder.empty()
        
        return recognized_students
    
    def verify_face(self, face_image, student_id):
        """Verify if a face belongs to a specific student"""
        recognized_id, confidence = self.recognize_face(face_image)
        return recognized_id == student_id and confidence < 80
    
    def get_training_status(self):
        """Get current training status"""
        return {
            'is_trained': len(self.label_map) > 0,
            'num_students': len(self.label_map),
            'student_ids': list(self.label_map.keys())
        }