import os
import sys

def create_desktop_shortcut():
    if sys.platform != 'win32':
        print("Desktop shortcut creation is currently only supported on Windows.")
        return

    try:
        import win32com.client
    except ImportError:
        print("pywin32 is required to create a desktop shortcut on Windows.")
        print("Please run: pip install pywin32")
        return

    desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
    shortcut_path = os.path.join(desktop_path, "GitHub Sync.lnk")
    
    # Calculate paths
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    launcher_path = os.path.join(project_root, "launcher.py")
    icon_path = os.path.join(project_root, "assets", "icon.ico")
    
    if not os.path.exists(launcher_path):
        print(f"Error: Launcher not found at {launcher_path}")
        return

    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut = shell.CreateShortCut(shortcut_path)
    
    # Target is pythonw.exe to run without a console window, or python.exe for console
    # Let's use pythonw.exe so it runs as a pure GUI app
    python_exe = sys.executable.replace("python.exe", "pythonw.exe")
    if not os.path.exists(python_exe):
        python_exe = sys.executable # fallback
        
    shortcut.Targetpath = python_exe
    shortcut.Arguments = f'"{launcher_path}"'
    shortcut.WorkingDirectory = project_root
    
    if os.path.exists(icon_path):
        shortcut.IconLocation = icon_path
    else:
        print("Note: Icon not found, standard python icon will be used.")
    
    shortcut.save()
    print(f"Desktop shortcut created successfully at: {shortcut_path}")

if __name__ == "__main__":
    create_desktop_shortcut()
