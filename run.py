import os
import sys
import time
import webbrowser
import subprocess

def main():
    print("==========================================================")
    print("   Uber Pure Standalone Data Engineering Project Showcase ")
    print("==========================================================")
    
    project_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_dir)
    
    # Check for virtual environment python
    venv_python = os.path.join(project_dir, "venv", "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print(f"Error: Virtual environment python not found at {venv_python}")
        print("Please set up the virtual environment first.")
        sys.exit(1)
        
    print("Starting Flask web server on port 5001...")
    
    # Launch flask server in a subprocess
    server_process = None
    try:
        server_process = subprocess.Popen(
            [venv_python, "app.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        
        # Give the server a moment to start
        print("Waiting for server to initialize...")
        time.sleep(2)
        
        url = "http://localhost:5001"
        print(f"Opening web browser to: {url}")
        webbrowser.open(url)
        
        print("\nServer is running! Press Ctrl+C in this terminal to stop.")
        print("------------------- SERVER LOGS --------------------------")
        
        # Stream logs in real-time to this terminal
        while True:
            line = server_process.stdout.readline()
            if not line:
                break
            print(line, end="")
            
    except KeyboardInterrupt:
        print("\nStopping web server...")
    except Exception as e:
        print(f"Error running server: {e}")
    finally:
        if server_process:
            server_process.terminate()
            try:
                server_process.wait(timeout=2)
                print("Server stopped.")
            except subprocess.TimeoutExpired:
                server_process.kill()
                print("Server killed.")

if __name__ == "__main__":
    main()
