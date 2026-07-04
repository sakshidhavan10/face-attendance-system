import streamlit as st
from database import Database
import bcrypt
from config import COOKIE_NAME, COOKIE_EXPIRY_DAYS, SECRET_KEY

db = Database()

def initialize_authenticator():
    """Initialize the authenticator"""
    users = db.get_all_users()
    
    credentials = {'usernames': {}}
    
    if users:
        for user in users:
            # Check if password field exists
            if 'password' in user:
                credentials['usernames'][user['username']] = {
                    'email': user.get('email', ''),
                    'name': user.get('name', user['username']),
                    'password': user['password'],
                    'role': user.get('role', 'student')
                }
    
    # Import here to avoid circular imports
    import streamlit_authenticator as stauth
    
    authenticator = stauth.Authenticate(
        credentials,
        COOKIE_NAME,
        SECRET_KEY,
        COOKIE_EXPIRY_DAYS
    )
    
    return authenticator

def login():
    """Handle user login"""
    authenticator = initialize_authenticator()
    
    # Try different login method based on streamlit-authenticator version
    try:
        # For newer versions
        name, authentication_status, username = authenticator.login(
            location='main',
            max_login_attempts=3
        )
    except TypeError:
        try:
            # For older versions (without location parameter)
            name, authentication_status, username = authenticator.login('Login', 'main')
        except:
            # Fallback method
            name, authentication_status, username = authenticator.login('Login')
    
    if authentication_status:
        st.session_state['authentication_status'] = True
        st.session_state['username'] = username
        st.session_state['name'] = name
        
        # Get user role
        user = db.get_user(username)
        if user:
            st.session_state['role'] = user.get('role', 'student')
            st.session_state['user_id'] = user.get('id')
        
        st.success(f"Welcome {name}!")
        st.rerun()
    
    elif authentication_status == False:
        st.error('Username/password is incorrect')
    
    elif authentication_status == None:
        st.warning('Please enter your username and password')

def signup():
    """Handle user signup"""
    st.subheader("Create New Account")
    
    with st.form("signup_form"):
        name = st.text_input("Full Name")
        username = st.text_input("Username")
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        confirm_password = st.text_input("Confirm Password", type="password")
        role = st.selectbox("Role", ["student"])  # Only students can sign up
        
        submit = st.form_submit_button("Sign Up")
        
        if submit:
            if password != confirm_password:
                st.error("Passwords do not match")
                return
            
            if len(password) < 6:
                st.error("Password must be at least 6 characters")
                return
            
            # Check if username exists
            if db.get_user(username):
                st.error("Username already exists")
                return
            
            # Create user
            user_id = db.create_user(username, password, email, name, role)
            if user_id:
                st.success("Account created successfully! Please login.")
                st.session_state['show_signup'] = False
                st.rerun()
            else:
                st.error("Error creating account")

def logout():
    """Handle user logout"""
    # Clear session state
    for key in ['authentication_status', 'username', 'name', 'role', 'user_id', 'show_signup']:
        if key in st.session_state:
            del st.session_state[key]
    
    st.rerun()

def check_authentication():
    """Check if user is authenticated"""
    return st.session_state.get('authentication_status', False)

def check_role(allowed_roles):
    """Check if user has required role"""
    user_role = st.session_state.get('role', '')
    return user_role in allowed_roles