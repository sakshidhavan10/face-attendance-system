import base64
import json
import os
import pickle
import shutil
from datetime import datetime

import cv2
import numpy as np

from config import (
    FACE_CASCADE_PATH,
    FACE_CONFIDENCE_THRESHOLD,
    FACE_MATCH_STREAK,
    FACE_MIN_BRIGHTNESS,
    FACE_MIN_CONTRAST,
    FACE_MIN_SHARPNESS,
    TRAINING_IMAGES_COUNT,
)


class FaceRecognitionService:
    def __init__(self, dataset_dir="dataset", models_dir="models", confidence_threshold=FACE_CONFIDENCE_THRESHOLD):
        self.dataset_dir = dataset_dir
        self.models_dir = models_dir
        self.model_path = os.path.join(models_dir, "trained_model.yml")
        self.label_map_path = os.path.join(models_dir, "label_map.pkl")
        self.confidence_threshold = confidence_threshold
        self.face_cascade = cv2.CascadeClassifier(FACE_CASCADE_PATH)
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        self.label_map = {}
        self.reverse_label_map = {}
        self.match_streaks = {}

        os.makedirs(self.dataset_dir, exist_ok=True)
        os.makedirs(self.models_dir, exist_ok=True)
        self.load_model()

    def load_model(self):
        if os.path.exists(self.model_path) and os.path.exists(self.label_map_path):
            if os.path.getsize(self.model_path) > 0:
                self.recognizer.read(self.model_path)
                with open(self.label_map_path, "rb") as handle:
                    self.label_map = pickle.load(handle)
                self.reverse_label_map = {label: student_id for student_id, label in self.label_map.items()}
                return True

        self.label_map = {}
        self.reverse_label_map = {}
        return False

    def preprocess_face(self, face_image):
        if face_image is None:
            return None

        if len(face_image.shape) == 3:
            gray = cv2.cvtColor(face_image, cv2.COLOR_BGR2GRAY)
        else:
            gray = face_image.copy()

        resized = cv2.resize(gray, (200, 200))
        denoised = cv2.GaussianBlur(resized, (3, 3), 0)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        normalized = clahe.apply(denoised)
        return normalized

    def assess_face_quality(self, face_image):
        if face_image is None:
            return {
                "valid": False,
                "brightness": 0,
                "contrast": 0,
                "sharpness": 0,
                "reason": "No face image available.",
            }

        brightness = float(np.mean(face_image))
        contrast = float(np.std(face_image))
        sharpness = float(cv2.Laplacian(face_image, cv2.CV_64F).var())

        valid = (
            brightness >= FACE_MIN_BRIGHTNESS
            and contrast >= FACE_MIN_CONTRAST
            and sharpness >= FACE_MIN_SHARPNESS
        )

        reason = ""
        if brightness < FACE_MIN_BRIGHTNESS:
            reason = "Lighting is too low."
        elif contrast < FACE_MIN_CONTRAST:
            reason = "Face contrast is too low."
        elif sharpness < FACE_MIN_SHARPNESS:
            reason = "Image is too blurry."

        return {
            "valid": valid,
            "brightness": round(brightness, 2),
            "contrast": round(contrast, 2),
            "sharpness": round(sharpness, 2),
            "reason": reason,
        }

    def is_distinct_sample(self, new_sample, existing_samples):
        if not existing_samples:
            return True

        comparisons = []
        for sample in existing_samples[-5:]:
            delta = np.mean(cv2.absdiff(new_sample, sample))
            comparisons.append(delta)
        return max(comparisons) >= 6.5

    def decay_match_streaks(self, preserve_student_id=None):
        for student_id in list(self.match_streaks.keys()):
            if preserve_student_id is not None and student_id == preserve_student_id:
                continue
            self.match_streaks[student_id] = max(0, self.match_streaks.get(student_id, 0) - 1)

    def decode_data_url(self, data_url):
        if "," not in data_url:
            raise ValueError("Invalid image payload")

        _, encoded = data_url.split(",", 1)
        image_bytes = base64.b64decode(encoded)
        np_buffer = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(np_buffer, cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Unable to decode image")
        return image

    def extract_primary_face(self, image):
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        normalized = cv2.equalizeHist(gray)
        faces = self.face_cascade.detectMultiScale(normalized, 1.2, 5, minSize=(90, 90))
        if len(faces) == 0:
            return None, []

        x, y, w, h = max(faces, key=lambda item: item[2] * item[3])
        face_roi = normalized[y : y + h, x : x + w]
        processed = self.preprocess_face(face_roi)
        return processed, faces

    def extract_face_samples(self, frame_payloads, required_samples=TRAINING_IMAGES_COUNT):
        face_samples = []
        rejected_frames = 0
        for payload in frame_payloads:
            try:
                image = self.decode_data_url(payload)
                sample, _ = self.extract_primary_face(image)
                if sample is not None:
                    quality = self.assess_face_quality(sample)
                    if quality["valid"] and self.is_distinct_sample(sample, face_samples):
                        face_samples.append(sample)
                    else:
                        rejected_frames += 1
                else:
                    rejected_frames += 1
            except Exception:
                rejected_frames += 1
                continue

            if len(face_samples) >= required_samples:
                break

        return face_samples, rejected_frames

    def save_face_samples(self, student_id, face_samples):
        student_dir = os.path.join(self.dataset_dir, str(student_id))
        os.makedirs(student_dir, exist_ok=True)

        for filename in os.listdir(student_dir):
            existing_path = os.path.join(student_dir, filename)
            if os.path.isfile(existing_path):
                os.remove(existing_path)

        for index, face in enumerate(face_samples, start=1):
            file_path = os.path.join(student_dir, f"sample_{index:02d}.png")
            cv2.imwrite(file_path, face)

    def rebuild_model(self):
        faces = []
        labels = []
        self.label_map = {}
        self.reverse_label_map = {}

        student_dirs = []
        for entry in os.listdir(self.dataset_dir):
            full_path = os.path.join(self.dataset_dir, entry)
            if os.path.isdir(full_path) and entry.isdigit():
                student_dirs.append((int(entry), full_path))

        student_dirs.sort(key=lambda item: item[0])

        for label, (student_id, student_dir) in enumerate(student_dirs):
            image_names = sorted(
                name
                for name in os.listdir(student_dir)
                if name.lower().endswith((".png", ".jpg", ".jpeg"))
            )
            if not image_names:
                continue

            self.label_map[student_id] = label
            self.reverse_label_map[label] = student_id

            for image_name in image_names:
                image_path = os.path.join(student_dir, image_name)
                image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
                if image is None:
                    continue
                processed = self.preprocess_face(image)
                if processed is None:
                    continue
                faces.append(processed)
                labels.append(label)

        self.recognizer = cv2.face.LBPHFaceRecognizer_create()

        if not faces:
            for path in (self.model_path, self.label_map_path):
                if os.path.exists(path):
                    os.remove(path)
            return False

        self.recognizer.train(np.array(faces), np.array(labels))
        self.recognizer.write(self.model_path)
        with open(self.label_map_path, "wb") as handle:
            pickle.dump(self.label_map, handle)
        return True

    def register_student(self, student_id, frame_payloads, required_samples=TRAINING_IMAGES_COUNT):
        face_samples, rejected_frames = self.extract_face_samples(frame_payloads, required_samples=required_samples)
        if len(face_samples) < required_samples:
            return {
                "success": False,
                "message": f"Only detected {len(face_samples)} high-quality face samples. Improve lighting and hold still, then try again.",
                "sample_count": len(face_samples),
                "rejected_frames": rejected_frames,
            }

        self.save_face_samples(student_id, face_samples[:required_samples])
        self.rebuild_model()

        metadata = json.dumps(
            {
                "registered_at": datetime.utcnow().isoformat(),
                "samples": required_samples,
                "rejected_frames": rejected_frames,
                "model": "LBPH",
                "confidence_threshold": self.confidence_threshold,
            }
        )
        return {
            "success": True,
            "message": "Face registration completed successfully.",
            "sample_count": required_samples,
            "rejected_frames": rejected_frames,
            "metadata": metadata,
        }

    def remove_student(self, student_id):
        student_dir = os.path.join(self.dataset_dir, str(student_id))
        if os.path.isdir(student_dir):
            shutil.rmtree(student_dir)
        self.rebuild_model()
        self.match_streaks.pop(student_id, None)

    def recognize_frame(self, frame_payload):
        if not self.label_map:
            return []

        image = self.decode_data_url(frame_payload)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        normalized = cv2.equalizeHist(gray)
        faces = self.face_cascade.detectMultiScale(normalized, 1.2, 5, minSize=(90, 90))
        if len(faces) == 0:
            self.decay_match_streaks()
            return []
        detections = []

        for (x, y, w, h) in faces:
            face_roi = normalized[y : y + h, x : x + w]
            processed = self.preprocess_face(face_roi)
            quality = self.assess_face_quality(processed)
            quality_warning = quality["reason"] if quality and quality.get("reason") else ""

            student_id = None
            confidence = None
            matched = False
            reason = ""
            warning = quality_warning

            predictions = []
            if processed is not None:
                variants = [processed]
                variants.append(cv2.equalizeHist(processed))
                variants.append(cv2.GaussianBlur(processed, (3, 3), 0))

                if quality_warning:
                    # Try a lightly sharpened variant for soft laptop-camera frames.
                    variants.append(cv2.addWeighted(processed, 1.35, cv2.GaussianBlur(processed, (0, 0), 2.0), -0.35, 0))

                for variant in variants:
                    try:
                        label, variant_confidence = self.recognizer.predict(variant)
                        predictions.append((label, float(variant_confidence)))
                    except Exception:
                        continue

            label_votes = {}
            for label, variant_confidence in predictions:
                if variant_confidence < self.confidence_threshold:
                    label_votes.setdefault(label, []).append(variant_confidence)

            if label_votes:
                best_label, best_scores = max(label_votes.items(), key=lambda item: (len(item[1]), -sum(item[1]) / len(item[1])))
                predicted_student_id = self.reverse_label_map.get(best_label)
                avg_confidence = sum(best_scores) / len(best_scores)
                self.decay_match_streaks(preserve_student_id=predicted_student_id)
                if predicted_student_id is not None:
                    self.match_streaks[predicted_student_id] = self.match_streaks.get(predicted_student_id, 0) + 1

                if predicted_student_id is not None and self.match_streaks.get(predicted_student_id, 0) >= FACE_MATCH_STREAK:
                    student_id = predicted_student_id
                    confidence = avg_confidence
                    matched = True
                else:
                    confidence = avg_confidence
                    reason = "Stabilizing recognition..."
            else:
                self.decay_match_streaks()
                if quality_warning:
                    reason = quality_warning
                elif processed is None:
                    reason = "Face quality too low."
                else:
                    reason = "Confidence too low."

            detections.append(
                {
                    "x": int(x),
                    "y": int(y),
                    "w": int(w),
                    "h": int(h),
                    "student_id": student_id,
                    "confidence": round(float(confidence), 2) if confidence is not None else None,
                    "matched": matched,
                    "reason": reason,
                    "warning": warning if matched and warning else "",
                }
            )

        return detections

    def get_training_status(self):
        return {
            "is_trained": bool(self.label_map),
            "num_students": len(self.label_map),
            "student_ids": list(self.label_map.keys()),
            "confidence_threshold": self.confidence_threshold,
        }
