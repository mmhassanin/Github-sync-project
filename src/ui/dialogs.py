"""
UI Dialogs for GitHub Sync App.
Includes Commit dialog, Profile Creation dialog, and Settings dialog.
Uses refined CustomTkinter layouts (padx/pady, fills, weights) to prevent collapsing/overlapping.
"""
import customtkinter as ctk
import tkinter.filedialog
import threading
from src.utils.ai_helper import generate_commit_message

class SettingsDialog(ctk.CTkToplevel):
    """Modal dialog for managing the Global PAT."""
    
    def __init__(self, master, current_pat="", title="Global Settings", **kwargs):
        super().__init__(master, **kwargs)
        self.title(title)
        self.geometry("450x230")
        self.minsize(450, 230)
        
        self.transient(master)
        self.grab_set()
        
        self.new_pat = None
        self.deleted = False
        
        # Grid weighting ensures elements expand properly
        self.grid_columnconfigure(0, weight=1)
        
        self.title_label = ctk.CTkLabel(self, text="GitHub Access Configuration", font=("Roboto", 16, "bold"))
        self.title_label.grid(row=0, column=0, pady=(20, 5), padx=20, sticky="w")
        
        self.desc_label = ctk.CTkLabel(self, text="Store your Global Personal Access Token (PAT) here.\nIt will be encrypted locally and used for all profiles.", 
                                       text_color="gray", justify="left")
        self.desc_label.grid(row=1, column=0, pady=(0, 15), padx=20, sticky="w")
        
        # PAT Input
        self.pat_entry = ctk.CTkEntry(self, placeholder_text="ghp_xxxxxxxxx", show="*")
        if current_pat:
            self.pat_entry.insert(0, current_pat)
        self.pat_entry.grid(row=2, column=0, pady=5, padx=20, sticky="ew")
        
        # Error Label
        self.error_label = ctk.CTkLabel(self, text="", text_color="red")
        self.error_label.grid(row=3, column=0, pady=(0, 5), padx=20, sticky="w")
        
        # Action Buttons frame
        self.button_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.button_frame.grid(row=4, column=0, pady=(10, 20), padx=20, sticky="ew")
        self.button_frame.grid_columnconfigure((0, 1, 2), weight=1)
        
        self.cancel_button = ctk.CTkButton(self.button_frame, text="Cancel", fg_color="transparent", 
                                           border_width=1, text_color=("gray", "white"), 
                                           command=self.on_cancel)
        self.cancel_button.grid(row=0, column=0, padx=5, sticky="ew")
        
        # Optional Delete button if a PAT already exists
        if current_pat:
            self.delete_button = ctk.CTkButton(self.button_frame, text="Remove PAT", fg_color="#ff4d4d", hover_color="#cc0000",
                                               command=self.on_delete)
            self.delete_button.grid(row=0, column=1, padx=5, sticky="ew")
        else:
            # Dummy frame to take up space
            ctk.CTkFrame(self.button_frame, fg_color="transparent").grid(row=0, column=1, padx=5, sticky="ew")

        self.save_button = ctk.CTkButton(self.button_frame, text="Save PAT", command=self.on_save)
        self.save_button.grid(row=0, column=2, padx=5, sticky="ew")
        
        self.protocol("WM_DELETE_WINDOW", self.on_cancel)
        
    def on_cancel(self):
        self.destroy()
        
    def on_delete(self):
        self.deleted = True
        self.destroy()
        
    def on_save(self):
        pat = self.pat_entry.get().strip()
        if not pat:
            self.error_label.configure(text="Error: PAT cannot be empty.")
            return
            
        self.new_pat = pat
        self.destroy()

    def get_result(self):
        """Returns tuple (new_pat_string, is_deleted_boolean)"""
        self.master.wait_window(self)
        return self.new_pat, self.deleted


class CommitDialog(ctk.CTkToplevel):
    """Modal dialog for capturing a commit message, augmented with Local AI generation."""
    
    def __init__(self, master, git_manager=None, title="Commit Changes", **kwargs):
        super().__init__(master, **kwargs)
        self.title(title)
        self.geometry("420x300")
        self.minsize(420, 300)
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1) # Allow textbox to expand
        
        self.transient(master)
        self.grab_set()
        
        self.commit_message = None
        self.git_manager = git_manager
        
        # Header Frame: Label + AI Button
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, pady=(20, 5), padx=20, sticky="ew")
        self.header_frame.grid_columnconfigure(0, weight=1)
        
        self.label = ctk.CTkLabel(self.header_frame, text="Enter Commit Message:", font=("Roboto", 14, "bold"))
        self.label.grid(row=0, column=0, sticky="w")
        
        self.ai_btn = ctk.CTkButton(self.header_frame, text="✨ AI Generate", width=110,
                                    fg_color="#8b5cf6", hover_color="#7c3aed", # Purple aesthetic
                                    command=self.on_ai_generate)
        self.ai_btn.grid(row=0, column=1, sticky="e")
        
        self.text_box = ctk.CTkTextbox(self, height=120)
        self.text_box.grid(row=1, column=0, pady=5, padx=20, sticky="nsew")
        
        self.button_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.button_frame.grid(row=2, column=0, pady=(15, 20), padx=20, sticky="ew")
        self.button_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.cancel_button = ctk.CTkButton(self.button_frame, text="Cancel", fg_color="transparent", 
                                           border_width=1, text_color=("gray", "white"), 
                                           command=self.on_cancel)
        self.cancel_button.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.commit_button = ctk.CTkButton(self.button_frame, text="Commit & Push", 
                                           command=self.on_commit)
        self.commit_button.grid(row=0, column=1, padx=5, sticky="ew")
        
        self.protocol("WM_DELETE_WINDOW", self.on_cancel)
        
    def on_cancel(self):
        self.commit_message = None
        self.destroy()
        
    def on_commit(self):
        msg = self.text_box.get("1.0", "end-1c").strip()
        if not msg:
            msg = "Update from GitHub Sync App"
        self.commit_message = msg
        self.destroy()

    def on_ai_generate(self):
        """Spawns background thread gathering diff and querying LM Studio."""
        if not self.git_manager:
            self.text_box.delete("1.0", "end")
            self.text_box.insert("1.0", "Error: GitManager not attached. Cannot fetch diff.")
            return
            
        self.ai_btn.configure(state="disabled", text="Generating...")
        self.text_box.delete("1.0", "end")
        self.text_box.insert("1.0", "Asking LM Studio to evaluate code changes...")
        self.update()
        
        threading.Thread(target=self._ai_generate_thread, daemon=True).start()
        
    def _ai_generate_thread(self):
        diff = self.git_manager.get_uncommitted_diff()
        ai_msg = generate_commit_message(diff)
        self.after(0, lambda: self._on_ai_generate_finished(ai_msg))
        
    def _on_ai_generate_finished(self, msg):
        self.text_box.delete("1.0", "end")
        self.text_box.insert("1.0", msg)
        self.ai_btn.configure(state="normal", text="✨ AI Generate")

    def get_message(self):
        self.master.wait_window(self)
        return self.commit_message


class ProfileDialog(ctk.CTkToplevel):
    """Modal dialog for creating a new profile."""
    
    def __init__(self, master, title="Add Profile", **kwargs):
        super().__init__(master, **kwargs)
        self.title(title)
        self.geometry("450x420")
        self.minsize(450, 420)
        
        self.grid_columnconfigure(0, weight=1)
        
        self.transient(master)
        self.grab_set()
        
        self.profile_data = None
        
        self.title_label = ctk.CTkLabel(self, text="Create New Sync Profile", font=("Roboto", 16, "bold"))
        self.title_label.grid(row=0, column=0, pady=(20, 10), padx=20, sticky="w")
        
        # Form Container using grid vertically
        self.form_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.form_frame.grid(row=1, column=0, padx=20, sticky="ew")
        self.form_frame.grid_columnconfigure(0, weight=1)
        
        # dynamic vars
        self.create_repo_var = ctk.BooleanVar(value=False)
        self.is_private_var = ctk.BooleanVar(value=True) # default to Private
        
        # Form Fields
        self.name_entry = self.create_input(self.form_frame, 0, "Profile Name (*):", placeholder="My Project")
        self.folder_entry = self.create_folder_input(self.form_frame, 1, "Local Folder Path (*):", placeholder="C:/Projects/MyProject")
        
        # New: Auto-create repository UI
        self.repo_controls_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.repo_controls_frame.grid(row=2, column=0, pady=5, sticky="ew")
        self.repo_controls_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.create_checkbox = ctk.CTkCheckBox(self.repo_controls_frame, text="Create new repository on GitHub", 
                                               variable=self.create_repo_var, 
                                               command=self.toggle_repo_input)
        self.create_checkbox.grid(row=0, column=0, sticky="w")
        
        self.radio_frame = ctk.CTkFrame(self.repo_controls_frame, fg_color="transparent")
        self.radio_frame.grid(row=0, column=1, sticky="e")
        
        self.radio_private = ctk.CTkRadioButton(self.radio_frame, text="Private", variable=self.is_private_var, value=True)
        self.radio_private.pack(side="left", padx=5)
        self.radio_public = ctk.CTkRadioButton(self.radio_frame, text="Public", variable=self.is_private_var, value=False)
        self.radio_public.pack(side="left", padx=5)
        
        self.repo_entry = self.create_input(self.form_frame, 3, "GitHub Repo URL (*):", placeholder="https://github.com/user/repo.git")
        self.author_name_entry = self.create_input(self.form_frame, 4, "Author Name (optional):", placeholder="Jane Doe")
        self.author_email_entry = self.create_input(self.form_frame, 5, "Author Email (optional):", placeholder="jane@example.com")
        
        # Explicit Error Label
        self.error_label = ctk.CTkLabel(self, text="", text_color="red", font=("Roboto", 12, "bold"))
        self.error_label.grid(row=2, column=0, pady=5, padx=20, sticky="w")
        
        # Action Buttons
        self.button_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.button_frame.grid(row=3, column=0, pady=(10, 20), padx=20, sticky="ew")
        self.button_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.cancel_button = ctk.CTkButton(self.button_frame, text="Cancel", fg_color="transparent", 
                                           border_width=1, text_color=("gray", "white"), 
                                           command=self.on_cancel)
        self.cancel_button.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.save_button = ctk.CTkButton(self.button_frame, text="Save Profile", command=self.on_save)
        self.save_button.grid(row=0, column=1, padx=5, sticky="ew")
        
        self.protocol("WM_DELETE_WINDOW", self.on_cancel)
        
    def create_input(self, parent, row_idx, label_text, placeholder="", show=None):
        """Creates a standard labeled entry field anchored in a grid."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row_idx, column=0, pady=5, sticky="ew")
        frame.grid_columnconfigure(0, weight=1)
        
        label = ctk.CTkLabel(frame, text=label_text, font=("Roboto", 12))
        label.grid(row=0, column=0, sticky="w")
        
        entry = ctk.CTkEntry(frame, placeholder_text=placeholder, show=show)
        entry.grid(row=1, column=0, pady=(2, 0), sticky="ew")
        return entry
        
    def create_folder_input(self, parent, row_idx, label_text, placeholder=""):
        """Creates a folder entry field with an integrated Browse button."""
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid(row=row_idx, column=0, pady=5, sticky="ew")
        frame.grid_columnconfigure(0, weight=1)
        
        label = ctk.CTkLabel(frame, text=label_text, font=("Roboto", 12))
        label.grid(row=0, column=0, sticky="w")
        
        input_frame = ctk.CTkFrame(frame, fg_color="transparent")
        input_frame.grid(row=1, column=0, pady=(2, 0), sticky="ew")
        input_frame.grid_columnconfigure(0, weight=1)
        
        entry = ctk.CTkEntry(input_frame, placeholder_text=placeholder)
        entry.grid(row=0, column=0, padx=(0, 5), sticky="ew")
        
        browse_btn = ctk.CTkButton(input_frame, text="Browse", width=60, 
                                   command=lambda: self.browse_folder(entry))
        browse_btn.grid(row=0, column=1, sticky="w")
        return entry

    def browse_folder(self, entry_widget):
        folder = tkinter.filedialog.askdirectory(parent=self, title="Select Local Folder")
        if folder:
            entry_widget.delete(0, "end")
            entry_widget.insert(0, folder)
            
    def toggle_repo_input(self):
        """Enables/Disables the manual repository URL input based on auto-create checkbox."""
        if self.create_repo_var.get():
            self.repo_entry.configure(state="disabled", fg_color="#333333")
            self.radio_private.configure(state="normal")
            self.radio_public.configure(state="normal")
        else:
            self.repo_entry.configure(state="normal", fg_color=["#F9F9FA", "#343638"]) # Default CTkEntry colors
            self.radio_private.configure(state="disabled")
            self.radio_public.configure(state="disabled")
            
    def on_cancel(self):
        self.profile_data = None
        self.destroy()
        
    def on_save(self):
        """Validates input and saves profile data. Flags auto-creation requests."""
        name = self.name_entry.get().strip()
        folder = self.folder_entry.get().strip()
        repo = self.repo_entry.get().strip()
        author_name = self.author_name_entry.get().strip()
        author_email = self.author_email_entry.get().strip()
        
        create_new = self.create_repo_var.get()
        is_private = self.is_private_var.get()
        
        # Only demand repo URL if they aren't auto-creating one
        if not name or not folder or (not create_new and not repo):
            self.error_label.configure(text="Error: Name, Folder, and Repo (or Auto-Create) are required!")
            return
            
        try:
            self.profile_data = {
                "name": name,
                "local_folder": folder,
                "github_repo": repo,
                "author_name": author_name,
                "author_email": author_email,
                "create_new_repo": create_new,
                "is_private": is_private
            }
            self.destroy()
        except Exception as e:
            self.error_label.configure(text=f"Validation Error: {str(e)}")

    def get_profile(self):
        self.master.wait_window(self)
        return self.profile_data
