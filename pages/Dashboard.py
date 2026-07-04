import streamlit as st
from utils.styles import get_global_css
from database import Database
import pandas as pd
from datetime import date, timedelta
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Dashboard", page_icon="📊", layout="wide")
st.set_page_config(page_title="VisionMark", page_icon="👁️", layout="wide")
st.markdown(get_global_css(), unsafe_allow_html=True)

# Check authentication
if not st.session_state.get('authentication_status'):
    st.error("Please login first!")
    st.stop()

db = Database()

st.title("📊 Attendance Dashboard")

# Date selection
col1, col2 = st.columns(2)
with col1:
    selected_date = st.date_input("Select Date", date.today())
with col2:
    view_type = st.selectbox("View Type", ["Daily", "Weekly", "Monthly"])

# Get attendance data
today_attendance = db.get_today_attendance(selected_date)

if today_attendance:
    df = pd.DataFrame(today_attendance)
    
    # Metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Students", len(db.get_all_students()))
    with col2:
        st.metric("Present Today", len(df))
    with col3:
        st.metric("Absent Today", len(db.get_all_students()) - len(df))
    with col4:
        attendance_rate = (len(df) / len(db.get_all_students())) * 100 if len(db.get_all_students()) > 0 else 0
        st.metric("Attendance Rate", f"{attendance_rate:.1f}%")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        # Class-wise attendance pie chart
        class_counts = df['class'].value_counts()
        fig = px.pie(values=class_counts.values, names=class_counts.index, 
                     title="Attendance by Class")
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Timeline chart
        df['time'] = pd.to_datetime(df['time'], format='%H:%M:%S')
        time_counts = df.groupby(df['time'].dt.hour).size()
        fig = px.bar(x=time_counts.index, y=time_counts.values,
                    title="Attendance Timeline",
                    labels={'x': 'Hour', 'y': 'Number of Students'})
        st.plotly_chart(fig, use_container_width=True)
    
    # Detailed table
    st.subheader("Today's Attendance Details")
    display_df = df[['name', 'roll_number', 'class', 'time', 'status']]
    display_df.columns = ['Name', 'Roll Number', 'Class', 'Time', 'Status']
    st.dataframe(display_df, use_container_width=True, hide_index=True)
    
else:
    st.info(f"No attendance records for {selected_date}")