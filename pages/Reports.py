import streamlit as st
from utils.styles import get_global_css
from database import Database
import pandas as pd
import plotly.express as px
from datetime import date, timedelta

st.set_page_config(page_title="Reports", page_icon="📈")
st.set_page_config(page_title="VisionMark", page_icon="👁️", layout="wide")
st.markdown(get_global_css(), unsafe_allow_html=True)

# Check authentication and role
if not st.session_state.get('authentication_status'):
    st.error("Please login first!")
    st.stop()

if st.session_state.get('role') not in ['admin', 'teacher']:
    st.error("You don't have permission to access this page!")
    st.stop()

db = Database()

st.title("📈 Attendance Reports")

# Report type selection
report_type = st.selectbox(
    "Select Report Type",
    ["Daily Summary", "Monthly Summary", "Student-wise Report", "Class-wise Report"]
)

if report_type == "Daily Summary":
    selected_date = st.date_input("Select Date", date.today())
    
    attendance = db.get_today_attendance(selected_date)
    
    if attendance:
        df = pd.DataFrame(attendance)
        
        # Summary statistics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Present", len(df[df['status'] == 'Present']))
        with col2:
            st.metric("Absent", len(df[df['status'] == 'Absent']) if 'Absent' in df['status'].values else 0)
        with col3:
            st.metric("Total", len(df))
        
        # Pie chart
        status_counts = df['status'].value_counts()
        fig = px.pie(values=status_counts.values, names=status_counts.index, 
                     title=f"Attendance Distribution - {selected_date}")
        st.plotly_chart(fig)
        
        # Export
        csv = df.to_csv(index=False)
        st.download_button("Download Report", csv, f"daily_report_{selected_date}.csv")

elif report_type == "Monthly Summary":
    col1, col2 = st.columns(2)
    with col1:
        month = st.selectbox("Select Month", range(1, 13), index=date.today().month-1)
    with col2:
        year = st.selectbox("Select Year", range(2023, 2026), index=1)
    
    start_date = date(year, month, 1)
    if month == 12:
        end_date = date(year+1, 1, 1) - timedelta(days=1)
    else:
        end_date = date(year, month+1, 1) - timedelta(days=1)
    
    report = db.get_attendance_report(start_date, end_date)
    
    if report:
        df = pd.DataFrame(report)
        
        # Calculate attendance percentage
        df['attendance_percentage'] = (df['days_present'] / df['total_days'] * 100).round(1)
        
        st.dataframe(df, use_container_width=True)
        
        # Bar chart
        fig = px.bar(df, x='name', y='attendance_percentage', 
                    title=f"Monthly Attendance - {month}/{year}",
                    labels={'attendance_percentage': 'Attendance %', 'name': 'Student'})
        st.plotly_chart(fig)
        
        # Export
        csv = df.to_csv(index=False)
        st.download_button("Download Report", csv, f"monthly_report_{year}_{month}.csv")

elif report_type == "Student-wise Report":
    students = db.get_all_students()
    selected_student = st.selectbox("Select Student", [s['name'] for s in students])
    
    if selected_student:
        student_id = next(s['id'] for s in students if s['name'] == selected_student)
        attendance = db.get_student_attendance(student_id)
        
        if attendance:
            df = pd.DataFrame(attendance)
            
            # Statistics
            total_days = len(df)
            present_days = len(df[df['status'] == 'Present'])
            attendance_rate = (present_days / total_days * 100) if total_days > 0 else 0
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Days", total_days)
            with col2:
                st.metric("Present Days", present_days)
            with col3:
                st.metric("Attendance Rate", f"{attendance_rate:.1f}%")
            
            st.dataframe(df)
            
            # Timeline
            df['date'] = pd.to_datetime(df['date'])
            fig = px.scatter(df, x='date', y='status', title=f"Attendance Timeline - {selected_student}")
            st.plotly_chart(fig)

elif report_type == "Class-wise Report":
    students = db.get_all_students()
    classes = list(set([s['class'] for s in students]))
    selected_class = st.selectbox("Select Class", classes)
    
    if selected_class:
        # Get date range
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("Start Date", date.today() - timedelta(days=30))
        with col2:
            end_date = st.date_input("End Date", date.today())
        
        report = db.get_attendance_report(start_date, end_date, selected_class)
        
        if report:
            df = pd.DataFrame(report)
            df['attendance_percentage'] = (df['days_present'] / df['total_days'] * 100).round(1)
            
            st.dataframe(df)
            
            # Class performance chart
            fig = px.bar(df, x='name', y='attendance_percentage',
                        title=f"Class {selected_class} Attendance",
                        labels={'attendance_percentage': 'Attendance %', 'name': 'Student'})
            st.plotly_chart(fig)