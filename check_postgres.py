"""
Check if PostgreSQL is running on port 5433
Run: python check_postgres.py
"""

import socket

def check_port(host='localhost', port=5433):
    """Check if a port is open"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2)
    
    try:
        result = sock.connect_ex((host, port))
        if result == 0:
            print(f"✅ PostgreSQL is running on port {port}")
            return True
        else:
            print(f"❌ No service found on port {port}")
            return False
    except socket.gaierror:
        print(f"❌ Hostname {host} could not be resolved")
        return False
    except socket.error:
        print(f"❌ Could not connect to {host}:{port}")
        return False
    finally:
        sock.close()

if __name__ == "__main__":
    print("🔍 Checking PostgreSQL Connection")
    print("=" * 40)
    
    if check_port(port=5433):
        print("\n✅ Ready to connect!")
        print("\nNext steps:")
        print("1. Run: python setup_database.py")
        print("2. Run: python test_login.py")
        print("3. Run: streamlit run app.py")
    else:
        print("\n❌ PostgreSQL is not running on port 5433")
        print("\nTroubleshooting:")
        print("1. Start PostgreSQL service")
        print("2. Check PostgreSQL port in postgresql.conf")
        print("3. Verify firewall settings")