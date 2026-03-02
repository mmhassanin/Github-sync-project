"""
Folder Watcher module.
Uses watchdog to monitor local files for changes and trigger the UI.
"""
import os
import time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class ChangeHandler(FileSystemEventHandler):
    """Handles file system events and triggers debounced callbacks."""
    
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.last_triggered = 0
        self.debounce_seconds = 1.0  # Prevent multiple rapid triggers for a single save event

    def process_event(self, event):
        # Ignore directory events, focus on files
        if event.is_directory:
            return
            
        # Ignore changes in .git folder to prevent infinite loops from our own git operations
        path_parts = event.src_path.replace('\\', '/').split('/')
        if '.git' in path_parts:
            return
            
        current_time = time.time()
        if (current_time - self.last_triggered) > self.debounce_seconds:
            self.last_triggered = current_time
            self.callback()

    def on_modified(self, event):
        self.process_event(event)

    def on_created(self, event):
        self.process_event(event)

    def on_deleted(self, event):
        self.process_event(event)
        
    def on_moved(self, event):
        self.process_event(event)

class FolderWatcher:
    """Manages the watchdog observer thread for a specific local folder."""
    
    def __init__(self, folder_path, on_change_callback):
        self.folder_path = folder_path
        self.on_change_callback = on_change_callback
        self.observer = None

    def start(self):
        """Starts the background directory watcher."""
        if self.observer is not None:
            return
            
        if not os.path.exists(self.folder_path):
            print(f"Watchdog Error: Folder {self.folder_path} does not exist. Cannot start watcher.")
            return
            
        self.observer = Observer()
        event_handler = ChangeHandler(self.on_change_callback)
        self.observer.schedule(event_handler, self.folder_path, recursive=True)
        self.observer.start()

    def stop(self):
        """Stops the watcher thread cleanly."""
        if self.observer is not None:
            self.observer.stop()
            self.observer.join()
            self.observer = None
