"""Run the mind:  python main.py   then open http://127.0.0.1:8765/dashboard"""
import uvicorn
from config import APP_NAME, HOST, PORT
from api import app

if __name__ == "__main__":
    print(f"{APP_NAME} is waking up on http://{HOST}:{PORT}/dashboard")
    uvicorn.run(app, host=HOST, port=PORT)
