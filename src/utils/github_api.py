"""
GitHub REST API utility module.
Handles external requests to GitHub such as remote repository creation.
"""
import requests

def create_github_repo(repo_name, is_private, pat_token):
    """
    Creates a new GitHub repository for the authenticated user via their PAT.
    
    Args:
        repo_name (str): The desired name of the new repository.
        is_private (bool): True for private, False for public.
        pat_token (str): The decrypted Global Personal Access Token.
        
    Returns:
        str: The clone_url (e.g., https://github.com/user/repo_name.git) string.
        
    Raises:
        Exception: If the token is invalid, the repo already exists, or networking fails.
    """
    if not pat_token:
        raise ValueError("A Global PAT is required to automatically create repositories.")
        
    url = "https://api.github.com/user/repos"
    headers = {
        "Authorization": f"token {pat_token}", 
        "Accept": "application/vnd.github.v3+json"
    }
    payload = {
        "name": repo_name, 
        "private": is_private,
        "auto_init": False # Let git_manager handle the init/gitignore to keep flow identical
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
    except requests.exceptions.RequestException as e:
        raise ConnectionError(f"Network error when connecting to GitHub API: {e}")
        
    if response.status_code == 201:
        data = response.json()
        return data.get("clone_url")
        
    # Attempt to extract precise error message from GitHub
    error_data = {}
    try:
        error_data = response.json()
    except Exception:
        pass
        
    message = error_data.get("message", "Unknown error occurred.")
    
    if response.status_code == 401:
        raise PermissionError("Your Global PAT is invalid or expired. Check Settings.")
    elif response.status_code == 422:
        raise ValueError(f"Repository creation failed: {message} (Does a repo named '{repo_name}' already exist?)")
    else:
        raise Exception(f"GitHub API Error {response.status_code}: {message}")


def delete_github_repo(repo_url, pat_token):
    """
    Permanently deletes a repository from a user's GitHub account based on the clone URL.
    
    Args:
        repo_url (str): The clone URL (e.g., https://github.com/mmhassanin/my-repo.git)
        pat_token (str): The decrypted Global Personal Access Token.
        
    Returns:
        bool: True if deleted successfully.
        
    Raises:
        Exception: If the user lacks admin rights, URL is malformed, or networking fails.
    """
    import urllib.parse
    
    if not pat_token:
        raise ValueError("A Global PAT is required to delete repositories.")
        
    # Parse owner and repo name from URL
    try:
        parsed = urllib.parse.urlparse(repo_url)
        path_parts = parsed.path.strip("/").split("/")
        if len(path_parts) < 2:
            raise ValueError()
        
        owner = path_parts[-2]
        repo_name = path_parts[-1]
        if repo_name.endswith(".git"):
            repo_name = repo_name[:-4]
            
    except Exception:
        raise ValueError(f"Could not parse valid owner and repository name from URL: {repo_url}")
        
    url = f"https://api.github.com/repos/{owner}/{repo_name}"
    headers = {
        "Authorization": f"token {pat_token}", 
        "Accept": "application/vnd.github.v3+json"
    }
    
    try:
        response = requests.delete(url, headers=headers, timeout=10)
    except requests.exceptions.RequestException as e:
        raise ConnectionError(f"Network error when connecting to GitHub API: {e}")
        
    if response.status_code == 204:
        return True
        
    # Attempt to extract precise error message from GitHub
    error_data = {}
    try:
        error_data = response.json()
    except Exception:
        pass
        
    message = error_data.get("message", "Unknown error occurred.")
    
    if response.status_code == 403 or response.status_code == 401:
        raise PermissionError(f"Permission denied: {message} (Your PAT might missing the 'delete_repo' scope).")
    elif response.status_code == 404:
        raise ValueError(f"Repository not found on GitHub (it may have already been deleted).")
    else:
        raise Exception(f"GitHub API Error {response.status_code}: {message}")
