from config import WEB_HOST, WEB_PORT
from web_app import app


if __name__ == "__main__":
    app.run(host=WEB_HOST, port=WEB_PORT, debug=True)
