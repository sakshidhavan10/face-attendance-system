"""
Test database connection and user authentication
Run: python test_login.py
"""

import sys
from database import Database

def test_connection():
    print("🎓 Testing Database Connection")
    print("=" * 50)
    print("Using port: 5433")
    print("=" * 50)
    
    db = Database()
    
    # Test connection
    print("\n1. Testing database connection...")
    if db.connect():
        print("   ✅ Database connection successful!")
        db.disconnect()
    else:
        print("   ❌ Database connection failed!")
        print("\n   Troubleshooting:")
        print("   - Is PostgreSQL running on port 5433?")
        print("   - Check if database 'attendance_system' exists")
        print("   - Verify password in config.py")
        return False
    
    # Test get user
    print("\n2. Checking admin user...")
    user = db.get_user('admin')
    if user:
        print("   ✅ Admin user found!")
        print(f"   - Username: {user['username']}")
        print(f"   - Email: {user['email']}")
        print(f"   - Role: {user['role']}")
        print(f"   - Has password field: {'✅ Yes' if 'password' in user else '❌ No'}")
    else:
        print("   ❌ Admin user not found!")
        print("\n   Run: python setup_database.py")
        return False
    
    # Test password verification
    print("\n3. Testing password verification...")
    if db.verify_password('admin', 'admin123'):
        print("   ✅ Password verification working!")
    else:
        print("   ❌ Password verification failed!")
        print("\n   Run: python setup_database.py")
        return False
    
    # Test get all users
    print("\n4. Testing get_all_users()...")
    users = db.get_all_users()
    if users:
        print(f"   ✅ Found {len(users)} user(s)")
        for u in users:
            print(f"   - {u['username']} ({u['role']})")
    else:
        print("   ❌ No users found!")
        return False
    
    print("\n" + "=" * 50)
    print("✅ All tests passed successfully!")
    print("=" * 50)
    print("\nYou can now run: streamlit run app.py")
    return True

if __name__ == "__main__":
    success = test_connection()
    if not success:
        sys.exit(1)