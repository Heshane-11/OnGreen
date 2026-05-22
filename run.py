import uvicorn
import webbrowser
import threading
import time
import os
import sys

def open_browser():
    # Wait for the uvicorn server to start up
    time.sleep(1.5)
    url = "http://127.0.0.1:8000"
    print(f"\n[OnGreen Launcher] Starting dashboard in browser: {url}")
    webbrowser.open(url)

if __name__ == "__main__":
    # Make sure we are in the project root directory
    project_root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_root)
    
    # Add to path so backend module can be imported properly
    sys.path.insert(0, project_root)
    
    print("--------------------------------------------------")
    print("           OnGreen Habit & Task Manager           ")
    print("--------------------------------------------------")
    print("[OnGreen Launcher] Initializing Database & FastAPI Server...")
    
    # Start thread to open web browser
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.daemon = True
    browser_thread.start()
    
    # Start Uvicorn Server
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, log_level="info")
