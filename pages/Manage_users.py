import streamlit as st
from utils.styles import get_global_css
from database import Database
import pandas as pd

st.set_page_config(page_title="Manage Users", page_icon="⚙️")
st.set_page_config(page_title="VisionMark", page_icon="👁️", layout="wide")
st.markdown(get_global_css(), unsafe_allow_html=True)

# Check authentication and role
if not st.session_state.get('authentication_status'):
    st.error("Please login first!")
    st.stop()

if st.session_state.get('role') != 'admin':
    st.error("Admin access required!")
    st.stop()

db = Database()

st.title("⚙️ Manage Users")

# Tabs for different operations
tab1, tab2 = st.tabs(["View Users", "Add User"])

with tab1:
    st.subheader("All Users")
    
    users = db.get_all_users()
    if users:
        df = pd.DataFrame(users)
        df = df[['id', 'username', 'email', 'name', 'role', 'created_at']]
        df.columns = ['ID', 'Username', 'Email', 'Name', 'Role', 'Created At']
        
        st.dataframe(df, use_container_width=True, hide_index=True)
        
        # Delete user
        st.markdown("---")
        st.subheader("Delete User")
        
        user_to_delete = st.selectbox(
            "Select user to delete",
            options=[f"{u['name']} ({u['username']})" for u in users if u['username'] != 'admin']
        )
        
        if user_to_delete and st.button("Delete User", type="primary"):
            username = user_to_delete.split('(')[1].rstrip(')')
            user_id = next(u['id'] for u in users if u['username'] == username)
            
            if db.delete_user(user_id):
                st.success(f"User {username} deleted successfully!")
                st.rerun()
            else:
                st.error("Failed to delete user")

with tab2:
    st.subheader("Add New User")
    
    with st.form("add_user_form"):
        name = st.text_input("Full Name")
        username = st.text_input("Username")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        role = st.selectbox("Role", ["admin", "teacher", "student"])
        
        submit = st.form_submit_button("Add User")
        
        if submit:
            if not all([name, username, email, password]):
                st.error("All fields are required")
            else:
                user_id = db.create_user(username, password, email, name, role)
                if user_id:
                    st.success(f"User {username} created successfully!")
                    st.balloons()
                else:
                    st.error("Failed to create user")