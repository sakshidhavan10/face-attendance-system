"""
Test attendance marking directly
Run: python test_mark.py
"""

from database import Database
from datetime import date, datetime

db = Database()

print("🧪 Testing Direct Attendance Marking")
print("=" * 50)

# Get first student
students = db.get_all_students()
if not students:
    print("❌ No students found! Enroll a student first.")
    exit()

student = students[0]
print(f"Testing with: {student['name']} (ID: {student['id']})")

# Mark attendance
today = date.today()
now = datetime.now().strftime("%H:%M:%S")

print(f"\n📝 Attempting to mark attendance...")
print(f"   Date: {today}")
print(f"   Time: {now}")

result = db.mark_attendance(student['id'], today, now, 'Present')

if result.get('success'):
    print(f"✅ SUCCESS! Attendance marked with ID: {result['attendance_id']}")
elif result.get('status') == 'already_marked':
    print("attendance marked already")
else:
    print(f"❌ FAILED! {result.get('message', 'Could not mark attendance.')}")

# Verify
print("\n🔍 Verifying in database...")
records = db.get_today_attendance(today)
if records:
    print(f"Found {len(records)} records for today:")
    for r in records:
        print(f"   - {r['name']} at {r['time']}")
else:
    print("No records found!")
