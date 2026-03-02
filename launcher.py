"""
Smart Launcher & Process Manager for GitHub Sync App
Responsible for ensuring single-instance execution, forcefully terminating 
any leftover application processes, and launching the main UI cleanly.
"""
import os
import sys
import psutil
import subprocess
import time
import ctypes

PROCESS_IDENTIFIER = "--github-sync-app-instance"

def hide_console():
    """Forces the active Windows console window to vanish instantly."""
    if os.name == 'nt':
        try:
            hwnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd, 0)
        except Exception:
            pass

def kill_leftover_processes():
    """
    Finds and forcefully kills any running instances of this application,
    excluding the current launcher process itself. Ensures completely clean state.
    """
    current_pid = os.getpid()
    killed_any = False

    print("Checking for leftover application processes...")
    
    # First pass: Graceful termination
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['pid'] == current_pid:
                continue
                
            cmdline = proc.info.get('cmdline')
            if not cmdline:
                continue
                
            cmd_str = " ".join(cmdline).lower()
            
            if ('launcher.py' in cmd_str) or ('main.py' in cmd_str and 'src' in cmd_str) or (PROCESS_IDENTIFIER in cmd_str):
                print(f"Terminating leftover process: PID {proc.info['pid']} - {proc.info.get('name')}")
                proc.terminate()
                killed_any = True
                
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
            
    # Wait briefly for processes to terminate gracefully
    if killed_any:
        time.sleep(1)
        
    # Second pass: Force kill
    for proc in psutil.process_iter(['pid', 'cmdline']):
        try:
            if proc.info['pid'] == current_pid:
                continue
                
            cmdline = proc.info.get('cmdline')
            if not cmdline:
                 continue
                
            cmd_str = " ".join(cmdline).lower()
            if ('launcher.py' in cmd_str) or ('main.py' in cmd_str and 'src' in cmd_str) or (PROCESS_IDENTIFIER in cmd_str):
                print(f"Force killing process: PID {proc.info['pid']}")
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass

def launch_main_app():
    """Launches the main UI application as a subprocess."""
    main_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'main.py')
    
    if not os.path.exists(main_script):
        print(f"Error: Main application script not found at {main_script}")
        return None

    # Redirect execution to pythonw to prevent secondary consles
    python_exe = sys.executable.replace("python.exe", "pythonw.exe")
    if not os.path.exists(python_exe):
        python_exe = sys.executable

    print(f"Starting main application: {main_script}")
    
    # CREATE_NO_WINDOW flag
    creation_flags = 0x08000000 if os.name == 'nt' else 0
    
    return subprocess.Popen(
        [python_exe, main_script, PROCESS_IDENTIFIER],
        creationflags=creation_flags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def main():
    hide_console() # Hide instantly
    print("--- Starting GitHub Sync Smart Launcher ---")
    
    # 1. Forcefully kill any leftover processes
    kill_leftover_processes()
    print("Clean state ensured.")
    
    app_process = None
    try:
        # 2. Start the main application
        app_process = launch_main_app()
        if app_process:
            app_process.wait()
            
    except KeyboardInterrupt:
        print("\nReceived exit signal.")
    finally:
        print("\n--- Cleaning up and exiting ---")
        if app_process and app_process.poll() is None:
            print("Terminating main application process...")
            app_process.terminate()
            app_process.wait(timeout=3)
            
        kill_leftover_processes()
        print("Cleanup complete.")

if __name__ == "__main__":
    main()
