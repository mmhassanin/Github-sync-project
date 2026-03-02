"""
Configuration utilities for GitHub Sync App.
Handles app directories, environment variables, and encryption keys.
"""
import os
from cryptography.fernet import Fernet

# Application data directory (usually ~/.github_sync_app)
APP_DIR = os.path.join(os.path.expanduser("~"), ".github_sync_app")
KEY_FILE = os.path.join(APP_DIR, ".secret.key")

def ensure_app_dir():
    """Ensures the application directory exists."""
    os.makedirs(APP_DIR, exist_ok=True)

def get_encryption_key():
    """Retrieves or generates a Fernet encryption key."""
    ensure_app_dir()
    if not os.path.exists(KEY_FILE):
        key = Fernet.generate_key()
        with open(KEY_FILE, "wb") as f:
            f.write(key)
    else:
        with open(KEY_FILE, "rb") as f:
            key = f.read()
    return key
