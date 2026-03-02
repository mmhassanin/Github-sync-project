"""
Git Operations Manager.
Wraps GitPython to provide safe, PAT-authenticated initialization, 
fetching, rebasing, committing, and pushing.
"""
import os
import urllib.parse
from git import Repo, exc

class GitManager:
    """Handles Git operations tied to a specific user profile."""
    
    def __init__(self, profile, global_pat=""):
        """
        Initializes the GitManager with a specific profile.
        Ensures the local folder is a valid git repository and links it to the remote,
        injecting the Global Personal Access Token for seamless authentication.
        """
        self.profile = profile
        self.global_pat = global_pat
        self.local_folder = profile.get("local_folder")
        self.repo = self._get_or_init_repo()

    def _inject_pat_into_url(self, repo_url, pat_token):
        """
        Injects the GitHub PAT into the repository URL for authentication.
        Example: https://github.com/user/repo.git -> https://<TOKEN>@github.com/user/repo.git
        """
        if not pat_token:
            return repo_url
            
        try:
            parsed = urllib.parse.urlparse(repo_url)
            # Only inject if it's HTTPS/HTTP and doesn't already have credentials
            if parsed.scheme in ["http", "https"] and "@" not in parsed.netloc:
                new_netloc = f"{pat_token}@{parsed.netloc}"
                return parsed._replace(netloc=new_netloc).geturl()
        except Exception:
            pass # Fall back to original URL
            
        return repo_url

    def _get_or_init_repo(self):
        """Initializes repository, creates default .gitignore, and configures remote."""
        if not os.path.exists(self.local_folder):
            os.makedirs(self.local_folder, exist_ok=True)
            
        try:
            repo = Repo(self.local_folder)
        except exc.InvalidGitRepositoryError:
            repo = Repo.init(self.local_folder)
            
            # Smart Feature: Auto-generate .gitignore
            gitignore_path = os.path.join(self.local_folder, ".gitignore")
            if not os.path.exists(gitignore_path):
                with open(gitignore_path, "w", encoding="utf-8") as f:
                    f.write("__pycache__/\n*.pyc\n*.pyo\n.env\nvenv/\nnode_modules/\n.DS_Store\n")
                repo.git.add(".gitignore")
                repo.index.commit("chore: add default .gitignore")
        
        # Ensure remote exists and is configured with PAT
        raw_github_url = self.profile.get("github_repo")
        pat_token = self.global_pat
        
        if raw_github_url:
            auth_url = self._inject_pat_into_url(raw_github_url, pat_token)
            
            try:
                remote = repo.remote("origin")
                current_urls = list(remote.urls)
                # Note: URLs matching exact PATs are checked. If it differs (maybe PAT changed), update it.
                if current_urls and current_urls[0] != auth_url:
                    remote.set_url(auth_url)
            except ValueError:
                # "origin" remote does not exist
                repo.create_remote("origin", auth_url)
                
        # Set author config if provided
        author_name = self.profile.get("author_name")
        author_email = self.profile.get("author_email")
        if author_name and author_email:
            with repo.config_writer() as config:
                config.set_value("user", "name", author_name)
                config.set_value("user", "email", author_email)
                
        return repo

    def has_changes(self):
        """
        Returns True if there are untracked files, modified tracked files, 
        or local commits that have not been pushed to the remote.
        """
        try:
            # 1. Check if the working tree is dirty (untracked or modified files)
            if self.repo.is_dirty(untracked_files=True):
                return True
                
            # If there are no commits at all (empty repo), there's nothing to push
            if len(self.repo.heads) == 0:
                return False
                
            # 2. Check for unpushed commits
            active_branch = self.repo.active_branch
            
            # Check if remote exists
            try:
                origin = self.repo.remote("origin")
                origin.fetch()
            except ValueError:
                # No 'origin' remote configured yet, but we have local commits
                return True
            except exc.GitCommandError:
                # Can't fetch (maybe network down), assume we need to try pushing if we have commits
                return True

            # If remote branch exists, compare. If it doesn't exist, we definitely need to push.
            remote_ref = f"origin/{active_branch.name}"
            remote_branches = [ref.name for ref in origin.refs]
            
            if remote_ref not in remote_branches:
                # The local branch exists but hasn't been pushed to the remote yet
                return True
                
            # Compare local branch against remote branch: if local is ahead, we need to push
            commits_ahead = list(self.repo.iter_commits(f"{remote_ref}..{active_branch.name}"))
            if len(commits_ahead) > 0:
                return True

            return False
            
        except TypeError:
            # Detached head or similar edge case during initialization
            return False
        except Exception:
            # Safe fallback to prevent breaking UI polling
            return False

    def get_uncommitted_diff(self):
        """
        Extracts the uncommitted changes from the repository as a raw string diff.
        Falls back to untracked/staged mapping if HEAD is invalid (e.g., brand new repo).
        """
        try:
            # Try to get the standard delta against the last commit
            diff_text = self.repo.git.diff('HEAD')
            if diff_text.strip():
                return diff_text
        except exc.GitCommandError:
            pass # Usually means HEAD doesn't exist yet
            
        # Fallback 1: Get staged/unstaged changes directly without HEAD
        try:
            diff_text = self.repo.git.diff()
            if not diff_text.strip():
                # Fallback 2: Just list new untracked files if totally blank
                untracked = self.repo.untracked_files
                if untracked:
                    diff_text = "New Untracked Files:\n" + "\n".join(untracked)
            return diff_text
        except Exception as e:
            return f"Error extracting diff: {e}"

    def commit_and_push(self, commit_message):
        """
        Stages all changes, commits them with the given message, safely pulls
        from remote to prevent conflicts, and pushes.
        """
        try:
            if not self.has_changes():
                return False, "No changes to commit."
                
            # Stage everything
            self.repo.git.add(A=True)
            
            # Commit
            self.repo.index.commit(commit_message)
            
            # Identify active branch or default to 'main'
            try:
                active_branch_name = self.repo.active_branch.name
            except TypeError:
                # Detached head or new repo
                if 'main' not in [h.name for h in self.repo.heads]:
                    new_branch = self.repo.create_head('main')
                    self.repo.head.reference = new_branch
                    # reset head to correctly set working tree
                    self.repo.head.reset(index=True, working_tree=True)
                else:
                    self.repo.heads.main.checkout()
                active_branch_name = "main"
                
            # Smart Feature: Safe Pull before pushing
            try:
                origin = self.repo.remote("origin")
                origin.fetch()
                
                # Check if the branch exists on the remote by fetching refs
                remote_branches = [ref.name for ref in origin.refs]
                if f"origin/{active_branch_name}" in remote_branches:
                    self.repo.git.pull("origin", active_branch_name, "--rebase")
            except exc.GitCommandError as e:
                err_msg = str(getattr(e, 'stderr', e))
                if "couldn't find remote ref" in err_msg:
                    pass # This means the remote branch is completely new. Proceed to push safely.
                else:
                    return False, f"Auto-pull failed (possible merge conflict): {err_msg}"

            # Push
            push_info = origin.push(refspec=f"HEAD:{active_branch_name}")
            
            # Check for push errors
            for info in push_info:
                if info.flags & info.ERROR:
                    return False, f"Push failed: {info.summary}"
            
            return True, "Successfully pushed changes to remote repository."
            
        except exc.GitCommandError as e:
            err_msg = str(getattr(e, 'stderr', e))
            return False, f"Git error: {err_msg}"
        except Exception as e:
            return False, f"Unexpected error: {e}"
