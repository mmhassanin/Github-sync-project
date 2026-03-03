"""
Main Application Window for GitHub Sync App.
Builds the CustomTkinter UI, manages state, coordinates threads,
and integrates MongoDB profiles with Global PAT Settings.
"""
import customtkinter as ctk
import threading
import os
import webbrowser
import pystray
from PIL import Image, ImageDraw
from src.core.profiles import ProfileManager
from src.core.git_manager import GitManager
from src.core.watcher import FolderWatcher
from src.ui.dialogs import CommitDialog, ProfileDialog, SettingsDialog
from src.utils.github_api import create_github_repo, delete_github_repo
import tkinter.messagebox as messagebox
import tkinter.filedialog as filedialog

# Global theme configuration
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class App(ctk.CTk):
    """Main UI application combining a sidebar and a dynamic dashboard."""
    
    def __init__(self):
        super().__init__()
        self.title("GitHub Sync App | Enterprise Edition")
        self.geometry("900x600")
        self.minsize(700, 450)
        
        self.active_profile = None
        self.git_manager = None
        self.watcher = None
        self.update_pending = False
        self._unpushed_notification_sent = False
        
        try:
            self.profile_manager = ProfileManager()
        except Exception as e:
            self._show_fatal_error(f"Database Connection Failed:\n{e}")
            return
            
        self._build_sidebar()
        self._build_main_dashboard()
        self._load_profiles_into_ui()
        
        self.tray_icon = None
        self.protocol("WM_DELETE_WINDOW", self.hide_window)
        
    def _show_fatal_error(self, message):
        """Displays a full-screen fatal error if DB fails to boot."""
        error_label = ctk.CTkLabel(self, text=message, font=("Roboto", 16, "bold"), text_color="red")
        error_label.pack(expand=True, padx=20, pady=20)
        
    def _build_sidebar(self):
        """Constructs the left sidebar for navigation, profiles, and settings."""
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar_frame = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, sticky="nsew")
        
        # Pushes buttons to top, bottom to bottom
        self.sidebar_frame.grid_rowconfigure(2, weight=1) 

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="GitHub Sync", font=ctk.CTkFont(size=22, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")

        # Profiles List container
        self.profiles_scrollable = ctk.CTkScrollableFrame(self.sidebar_frame, fg_color="transparent")
        self.profiles_scrollable.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

        # Bottom Buttons frame
        self.sidebar_bottom_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.sidebar_bottom_frame.grid(row=3, column=0, sticky="ew", padx=20, pady=20)
        self.sidebar_bottom_frame.grid_columnconfigure(0, weight=1)
        
        self.settings_btn = ctk.CTkButton(self.sidebar_bottom_frame, text="⚙ Settings (PAT)", 
                                          command=self.open_settings,
                                          fg_color="#3b3b3b", hover_color="#555555")
        self.settings_btn.grid(row=0, column=0, pady=(0, 10), sticky="ew")

        self.add_profile_btn = ctk.CTkButton(self.sidebar_bottom_frame, text="+ Add Profile", 
                                             command=self.add_profile_prompt,
                                             fg_color="#4CAF50", hover_color="#45a049")
        self.add_profile_btn.grid(row=1, column=0, sticky="ew")

    def _build_main_dashboard(self):
        """Constructs the right main view holding the active repository statuses."""
        self.main_frame = ctk.CTkFrame(self, corner_radius=10)
        self.main_frame.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(5, weight=1) # pushes update button upwards
        
        self.dashboard_title = ctk.CTkLabel(self.main_frame, text="Welcome", font=ctk.CTkFont(size=28, weight="bold"))
        self.dashboard_title.grid(row=0, column=0, padx=20, pady=(30, 10), sticky="nw")
        
        self.intro_label = ctk.CTkLabel(self.main_frame, text="Select a profile from the sidebar or add a new one\nto start mirroring local changes to GitHub.", 
                                        font=ctk.CTkFont(size=14), justify="left", text_color="gray")
        self.intro_label.grid(row=1, column=0, padx=20, pady=5, sticky="nw")
        
        # New structured info layout replacing the single repo_info_label
        self.info_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.info_frame.grid(row=2, column=0, padx=20, pady=5, sticky="ew") # Changed sticky to expand fully
        self.info_frame.grid_columnconfigure(1, weight=1) # Allow the path labels to soak up excess space
        self.info_frame.grid_remove() # Hidden initially
        
        # Local Path Row
        ctk.CTkLabel(self.info_frame, text="Local Directory:", font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=0, sticky="w", pady=2)
        self.local_path_label = ctk.CTkLabel(self.info_frame, text="", font=ctk.CTkFont(size=14), text_color="#aaaaaa", width=300, anchor="w")
        self.local_path_label.grid(row=0, column=1, padx=(10, 10), sticky="ew")
        
        self.copy_local_btn = ctk.CTkButton(self.info_frame, text="📋 Copy", width=70, height=26, fg_color="#374151", hover_color="#4B5563")
        self.copy_local_btn.grid(row=0, column=2, sticky="w")
        
        self.open_local_btn = ctk.CTkButton(self.info_frame, text="📁 Open Folder", width=120, height=26, fg_color="#4f46e5", hover_color="#4338ca")
        self.open_local_btn.grid(row=0, column=3, padx=(10, 0), sticky="w")
        
        self.edit_local_btn = ctk.CTkButton(self.info_frame, text="✏️ Change Folder", width=120, height=26, fg_color="#4f46e5", hover_color="#4338ca")
        self.edit_local_btn.grid(row=0, column=4, padx=(10, 0), sticky="w")
        
        # Remote URL Row
        ctk.CTkLabel(self.info_frame, text="Remote Origin:", font=ctk.CTkFont(size=14, weight="bold")).grid(row=1, column=0, sticky="w", pady=(10, 2))
        self.remote_url_label = ctk.CTkLabel(self.info_frame, text="", font=ctk.CTkFont(size=14), text_color="#aaaaaa", width=300, anchor="w")
        self.remote_url_label.grid(row=1, column=1, padx=(10, 10), pady=(10, 2), sticky="ew")
        
        self.copy_remote_btn = ctk.CTkButton(self.info_frame, text="📋 Copy", width=70, height=26, fg_color="#374151", hover_color="#4B5563")
        self.copy_remote_btn.grid(row=1, column=2, pady=(10, 2), sticky="w")
        
        self.open_remote_btn = ctk.CTkButton(self.info_frame, text="🌐 Open in Browser", width=120, height=26, fg_color="#4f46e5", hover_color="#4338ca")
        self.open_remote_btn.grid(row=1, column=3, padx=(10, 0), pady=(10, 2), sticky="w")
        
        # Status Frame grouping status text and copy button
        self.status_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.status_frame.grid(row=3, column=0, padx=20, pady=(20, 5), sticky="nw")
        
        self.status_label = ctk.CTkLabel(self.status_frame, text="", font=ctk.CTkFont(size=16, weight="bold"))
        self.status_label.pack(side="left", padx=(0, 10))
        
        self.copy_status_btn = ctk.CTkButton(self.status_frame, text="📋 Copy", width=60, height=24,
                                              command=lambda: self.copy_to_clipboard(self.status_label.cget("text")))
        self.copy_status_btn.pack(side="left")

        # Hidden by default, dynamically shown based on git differences
        self.update_btn = ctk.CTkButton(self.main_frame, text="Update (Commit & Push)", 
                                        font=ctk.CTkFont(size=15, weight="bold"),
                                        fg_color="#0066cc", hover_color="#0052a3",
                                        command=self.trigger_update)
        self.update_btn.grid(row=4, column=0, padx=20, pady=20, sticky="nw")
        self.update_btn.grid_remove() 
        
        # New: Delete Repo button (visible when profile selected)
        self.delete_btn = ctk.CTkButton(self.main_frame, text="Delete Repo from GitHub", 
                                        font=ctk.CTkFont(size=14, weight="bold"),
                                        fg_color="#ff4d4d", hover_color="#cc0000",
                                        command=self._delete_active_repo)
        self.delete_btn.grid(row=5, column=0, padx=20, pady=(20, 20), sticky="sw")
        self.delete_btn.grid_remove()
        
    def _load_profiles_into_ui(self):
        """Queries MongoDB to populate the sidebar buttons dynamically."""
        for widget in self.profiles_scrollable.winfo_children():
            widget.destroy()
            
        profiles = self.profile_manager.get_all_profiles()
        for p in profiles:
            btn = ctk.CTkButton(self.profiles_scrollable, text=p["name"], 
                                fg_color="transparent", border_width=1,
                                hover_color="#333333",
                                command=lambda pid=p["id"]: self.select_profile(pid))
            btn.pack(pady=5, fill="x")

    def open_settings(self):
        """Spawns the Global settings PAT modal."""
        current_pat = self.profile_manager.settings.get_global_pat()
        dialog = SettingsDialog(self, current_pat=current_pat)
        new_pat, deleted = dialog.get_result()
        
        if deleted:
            self.profile_manager.settings.remove_global_pat()
            self.status_label.configure(text="Global PAT removed successfully.", text_color="#10B981")
        elif new_pat:
            self.profile_manager.settings.save_global_pat(new_pat)
            self.status_label.configure(text="Global PAT encrypted & stored.", text_color="#10B981")

    def add_profile_prompt(self):
        """Opens the UI dialog for creating a new profile. Handles dynamic repo creation."""
        dialog = ProfileDialog(self)
        # Initialize toggle state immediately
        dialog.toggle_repo_input() 
        data = dialog.get_profile()
        
        if data:
            try:
                # 1. Check if user wants us to ping the GitHub API first
                if data.pop("create_new_repo", False):
                    self.status_label.configure(text=f"Creating repository '{data['name']}'...", text_color="yellow")
                    self.update() # Force UI paint
                    
                    global_pat = self.profile_manager.settings.get_global_pat()
                    
                    # 2. Network Call natively
                    clone_url = create_github_repo(data["name"], data.pop("is_private", True), global_pat)
                    
                    # 3. Inject returned URL into standard payload
                    data["github_repo"] = clone_url

                # Safe injection of remaining elements
                if "is_private" in data:
                    del data["is_private"]
                    
                self.profile_manager.add_profile(**data)
                self._load_profiles_into_ui()
                self.status_label.configure(text="Profile saved successfully.", text_color="#10B981")
            except Exception as e:
                self.status_label.configure(text=f"Error: {str(e)}", text_color="red")
            
    def select_profile(self, profile_id):
        """Swaps the dashboard view to the newly selected profile."""
        profile = self.profile_manager.get_profile(profile_id)
        if not profile: return
        
        self.intro_label.grid_remove()
        self.active_profile = profile
        self._unpushed_notification_sent = False
        self.dashboard_title.configure(text=profile["name"])
        
        # Hydrate info elements
        self.local_path_label.configure(text=profile['local_folder'])
        self.remote_url_label.configure(text=profile['github_repo'])
        
        self.copy_local_btn.configure(command=lambda p=profile['local_folder']: self.copy_to_clipboard(p))
        self.copy_remote_btn.configure(command=lambda p=profile['github_repo']: self.copy_to_clipboard(p))
        
        self.open_local_btn.configure(command=lambda p=profile['local_folder']: self.open_local_folder(p))
        self.open_remote_btn.configure(command=lambda p=profile['github_repo']: self.open_remote_url(p))
        
        self.edit_local_btn.configure(command=self.change_local_directory)
        
        # Show structured info UI
        self.info_frame.grid()
        
        # Display the delete button
        self.delete_btn.grid()
        
        # Cease previous watcher locks
        if self.watcher:
            self.watcher.stop()
            self.watcher = None
            
        try:
            # Inject Global PAT retrieved safely from MongoDB via ProfileManager Settings block
            global_pat = self.profile_manager.settings.get_global_pat()
            
            if not global_pat:
                self.status_label.configure(text="Warning: No Global PAT set. Pushes may fail.", text_color="orange")
            else:
                self.status_label.configure(text="Status: Loaded repository", text_color="white")
                
            self.git_manager = GitManager(profile, global_pat=global_pat)
            
            # Sub-poll check to force UI visibility
            self.after(50, self.check_changes) 
            
            # Reignite Watchdog
            self.watcher = FolderWatcher(profile["local_folder"], self.on_folder_changed)
            self.watcher.start()
            
        except Exception as e:
            self.status_label.configure(text=f"Init Error: {str(e)}", text_color="red")
            self.git_manager = None
            self.update_btn.grid_remove()

    def on_folder_changed(self):
        """Triggered asynchronously by the watchdog native thread."""
        if not self.update_pending:
            self.update_pending = True
            self.after(500, self.check_changes) # Ensure TK main thread

    def check_changes(self):
        """Queries GitPython to determine if untracked/modified files exist."""
        self.update_pending = False
        if not self.git_manager: return
        
        try:
            has_changes = self.git_manager.has_changes()
            if has_changes:
                self.status_label.configure(text="Status: Uncommitted changes detected!", text_color="orange")
                self.update_btn.grid()
                
                # Ensure the tray icon exists and we haven't already sent a notification for this batch of changes
                if hasattr(self, 'tray_icon') and self.tray_icon is not None:
                    if not getattr(self, '_unpushed_notification_sent', False):
                        profile_name = self.active_profile.get('name', 'Project') if hasattr(self, 'active_profile') and self.active_profile else 'Project'
                        try:
                            self.tray_icon.notify(
                                "New local changes detected. Ready to commit and push.",
                                title=f"GitHub Sync: {profile_name}"
                            )
                            self._unpushed_notification_sent = True
                        except Exception as e:
                            print(f"Notification failed: {e}")
            else:
                self.status_label.configure(text="Status: Up-to-date", text_color="#10B981") # Emerald Check
                self.update_btn.grid_remove()
        except Exception as e:
             self.status_label.configure(text=f"Error checking changes: {str(e)}", text_color="red")

    def trigger_update(self):
        """Opens commit dialog and spawns background thread to safe-push."""
        if not self.git_manager: return
        
        dialog = CommitDialog(self, git_manager=self.git_manager)
        commit_msg = dialog.get_message()
        if commit_msg:
            # Disable updates while pushing
            self.status_label.configure(text="Status: Fetching, Committing, and Pushing...", text_color="yellow")
            self.update_btn.grid_remove()
            self.update() 
            
            threading.Thread(target=self._push_changes_thread, args=(commit_msg,), daemon=True).start()

    def _push_changes_thread(self, commit_msg):
        success, msg = self.git_manager.commit_and_push(commit_msg)
        # Safely invoke TK UI modification
        self.after(0, lambda: self._on_push_finished(success, msg))
        
    def _on_push_finished(self, success, msg):
        if success:
            self.status_label.configure(text=f"Status: {msg}", text_color="#10B981")
            self.update_btn.grid_remove()
            self._unpushed_notification_sent = False
        else:
            self.status_label.configure(text=f"Error: {msg}", text_color="red")
            self.update_btn.grid() # Allow retry

    def _delete_active_repo(self):
        """Asks for confirmation before deleting the remote repository."""
        if not self.active_profile: return
        
        confirm = messagebox.askyesno("Delete Repository", 
                                      f"Are you sure you want to permanently delete formatting '{self.active_profile['name']}' from GitHub?\n\nThis action cannot be undone.")
        if not confirm: return
        
        self.status_label.configure(text="Deleting repository from GitHub...", text_color="yellow")
        self.delete_btn.configure(state="disabled")
        self.update_btn.grid_remove()
        self.update()
        
        global_pat = self.profile_manager.settings.get_global_pat()
        repo_url = self.active_profile["github_repo"]
        
        threading.Thread(target=self._trigger_deletion_thread, args=(repo_url, global_pat), daemon=True).start()
        
    def _trigger_deletion_thread(self, repo_url, pat):
        try:
            delete_github_repo(repo_url, pat)
            self.after(0, lambda: self._on_deletion_finished(True, "Repository deleted successfully from GitHub!"))
        except Exception as e:
            self.after(0, lambda: self._on_deletion_finished(False, str(e)))
            
    def _on_deletion_finished(self, success, msg):
        self.delete_btn.configure(state="normal")
        if success:
            self.status_label.configure(text=msg, text_color="#10B981")
            
            # Optionally ask if they want to discard the local profile track as well
            if messagebox.askyesno("Delete Local Track", "Would you also like to remove this profile from the GitHub Sync App tracking? (Local files will be spared)"):
                self.profile_manager.delete_profile(self.active_profile["id"])
                self.active_profile = None
                self.dashboard_title.configure(text="Welcome")
                self.info_frame.grid_remove()
                self.status_label.configure(text="")
                self.delete_btn.grid_remove()
                self._load_profiles_into_ui()
                self.intro_label.grid()
        else:
            self.status_label.configure(text=f"Deletion Failed: {msg}", text_color="red")
            self.update_btn.grid()
            
    def copy_to_clipboard(self, text_to_copy):
        """Copies text to the system clipboard and flashes visual feedback."""
        if not text_to_copy: return
        
        self.clipboard_clear()
        self.clipboard_append(text_to_copy)
        self.status_label.configure(text="Copied to clipboard!", text_color="#10B981") # Green feedback
        
    def change_local_directory(self):
        """Allows the user to change the linked local folder for the active profile dynamically."""
        if not self.active_profile: return
        
        new_dir = filedialog.askdirectory(title="Select New Local Folder")
        if new_dir and new_dir != self.active_profile.get("local_folder"):
            try:
                self.profile_manager.update_profile(self.active_profile["id"], local_folder=new_dir)
                self.select_profile(self.active_profile["id"])
                self.status_label.configure(text="Local directory updated successfully!", text_color="#10B981")
            except Exception as e:
                self.status_label.configure(text=f"Error updating directory: {str(e)}", text_color="red")
                
    def open_local_folder(self, path):
        """Dispatches an operating system call to open the native file explorer."""
        if os.path.exists(path):
            os.startfile(path)
        else:
            self.status_label.configure(text="Error: Local folder does not exist.", text_color="red")
            
    def open_remote_url(self, url):
        """Dispatches an operating system call to spawn the default web browser."""
        if url:
            webbrowser.open(url)
        else:
            self.status_label.configure(text="Error: Invalid repository URL.", text_color="red")

    def hide_window(self):
        """Hides the main Tkinter window and spawns the tray icon."""
        self.withdraw()
        self.create_tray_icon()

    def create_tray_icon(self):
        """Constructs and runs the pystray background daemon."""
        menu_items = (
            pystray.MenuItem('Open', self.show_window),
            pystray.MenuItem('Show Log', self.show_log_window),
            pystray.MenuItem('Close', self.quit_window)
        )
        
        try:
            image = Image.open("assets/icon.ico")
        except FileNotFoundError:
            # Generate a solid blue fallback image if icon.ico is missing
            image = Image.new('RGB', (64, 64), color='blue')
            draw = ImageDraw.Draw(image)
            draw.rectangle([16, 16, 48, 48], fill='white')
            
        self.tray_icon = pystray.Icon("GitHub Sync", image, "GitHub Sync", menu=pystray.Menu(*menu_items))
        
        # Run tray in a background thread to prevent Tkinter freezing
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def show_window(self, icon, item):
        """Restores the UI from the tray."""
        icon.stop()
        self.after(0, self.deiconify)

    def show_log_window(self, icon, item):
        """Spawns an ephemeral Log checking window."""
        self.after(0, self._open_log_dialog)

    def quit_window(self, icon, item):
        """Terminates the application cleanly from the tray."""
        icon.stop()
        self.after(0, self.quit)
        self.after(0, self.destroy)

    def _open_log_dialog(self):
        """Constructs a basic UI skeleton for the system logs view."""
        log_win = ctk.CTkToplevel(self)
        log_win.title("System Logs")
        log_win.geometry("500x350")
        log_win.minsize(400, 300)
        
        text_box = ctk.CTkTextbox(log_win, font=ctk.CTkFont(family="Consolas", size=12))
        text_box.pack(expand=True, fill="both", padx=10, pady=10)
        text_box.insert("1.0", "System started...\nWatching for file changes...\n[Daemon Active]")
        text_box.configure(state="disabled")

    def destroy(self):
        """Cleanup file hooks cleanly."""
        if self.watcher:
            self.watcher.stop()
        super().destroy()

if __name__ == "__main__":
    app = App()
    app.mainloop()
