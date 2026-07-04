"""
Check if all directories and files are properly set up
Run: python check_setup.py
"""

import os
import sys

def check_setup():
    print("🔍 Checking Face Attendance System Setup")
    print("=" * 50)
    
    # Check directories
    directories = ['models', 'pages', 'dataset', 'utils']
    
    for directory in directories:
        if os.path.exists(directory):
            print(f"✅ {directory}/ exists")
            
            # Check write permissions
            test_file = os.path.join(directory, '.test_write')
            try:
                with open(test_file, 'w') as f:
                    f.write('test')
                os.remove(test_file)
                print(f"   ✅ Write permission OK")
            except:
                print(f"   ❌ No write permission!")
        else:
            print(f"📁 Creating {directory}/")
            os.makedirs(directory, exist_ok=True)
            print(f"   ✅ Created")
    
    print("\n" + "=" * 50)
    
    # Check model files
    model_path = 'models/trained_model.yml'
    label_path = 'models/label_map.pkl'
    
    if os.path.exists(model_path):
        size = os.path.getsize(model_path)
        print(f"✅ Model file exists ({size} bytes)")
    else:
        print(f"ℹ️ No existing model file (will be created on first enrollment)")
    
    if os.path.exists(label_path):
        print(f"✅ Label map exists")
    else:
        print(f"ℹ️ No label map file (will be created on first enrollment)")
    
    print("\n" + "=" * 50)
    print("✅ Setup check complete!")
    
    # Check OpenCV
    try:
        import cv2
        print(f"✅ OpenCV version: {cv2.__version__}")
        
        # Test face cascade
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        if os.path.exists(cascade_path):
            print(f"✅ Face cascade found")
        else:
            print(f"❌ Face cascade not found at: {cascade_path}")
            
    except ImportError:
        print("❌ OpenCV not installed!")
    
    print("\n" + "=" * 50)

if __name__ == "__main__":
    check_setup()