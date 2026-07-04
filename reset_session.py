"""
Run this script to reset Streamlit session
python reset_session.py
"""

import os
import shutil
import sys

def reset_streamlit():
    """Clear Streamlit cache and session"""
    
    print("🧹 Clearing Streamlit cache...")
    
    # Get Streamlit cache directory
    if sys.platform == 'win32':
        cache_dir = os.path.expanduser('~/.streamlit/cache')
    else:
        cache_dir = os.path.expanduser('~/.streamlit/cache')
    
    # Remove cache
    if os.path.exists(cache_dir):
        try:
            shutil.rmtree(cache_dir)
            print("✅ Cache cleared successfully!")
        except Exception as e:
            print(f"❌ Error clearing cache: {e}")
    else:
        print("ℹ️ No cache found")
    
    # Clear browser instructions
    print("\n📌 Next steps:")
    print("1. Close all browser tabs with Streamlit")
    print("2. Clear browser cache (Ctrl+Shift+Delete)")
    print("3. Run: streamlit run app.py --server.port 8501 --server.enableXsrfProtection false")
    
if __name__ == "__main__":
    reset_streamlit()