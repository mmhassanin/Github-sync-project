"""
Main Entry Point for GitHub Sync App UI
"""
import sys
import os

# Ensure the root project directory is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# We import inside main to ensure sys.path is updated first
def main():
    from src.ui.app import App
    try:
        app = App()
        app.mainloop()
    except Exception as e:
        print(f"Critical Application Error: {e}")

if __name__ == "__main__":
    # Check for process identifier if run via launcher
    if len(sys.argv) > 1 and sys.argv[1] == "--github-sync-app-instance":
        print("Application started by Smart Launcher with correct identifier.")
    else:
        print("Warning: Application started directly. Not tracked by Launcher.")
    
    main()
