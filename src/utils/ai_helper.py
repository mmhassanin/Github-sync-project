"""
LM Studio Local AI integration module.
Communicates natively with the LM Studio Local Server API via port 1234
to dynamically parse diffs and generate context-aware git commit messages.
"""
import requests

def generate_commit_message(diff_text):
    """
    Pings the local LM Studio server to generate a concise git commit message
    based strictly on the provided uncommitted diff logic.
    
    Args:
        diff_text (str): The raw git diff or listed untracked files.
        
    Returns:
        str: The AI-generated payload or an error string safely.
    """
    if not diff_text or not diff_text.strip():
        return "No code changes detected to generate a message for."
        
    base_url = "http://127.0.0.1:1234/v1"
    model_id = "local-model"
    
    # 1. Attempt to resolve active model ID dynamically
    try:
        res = requests.get(f"{base_url}/models", timeout=3)
        if res.status_code == 200:
            data = res.json()
            if "data" in data and len(data["data"]) > 0:
                model_id = data["data"][0].get("id", "local-model")
    except requests.exceptions.RequestException:
        return "Error: Cannot connect to LM Studio. Make sure the Local Server is running on port 1234."

    # 2. Build explicit Chat Completion Post
    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "system", 
                "content": "You are an expert programmer. Write a concise, professional Git commit message based on the provided code diff. Output ONLY the commit message, without quotes or explanations."
            },
            {
                "role": "user", 
                "content": f"Here is the code diff:\n\n{diff_text}"
            }
        ],
        "temperature": 0.3
    }
    
    try:
        res = requests.post(f"{base_url}/chat/completions", json=payload, timeout=25)
        res.raise_for_status()
        data = res.json()
        
        message = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return message.strip(' \n\t"\'')
        
    except requests.exceptions.Timeout:
        return "Error: LM Studio request timed out (model is busy or resolving slowly)."
    except requests.exceptions.RequestException as e:
        return f"Error connecting to LM Studio API: {e}"
    except Exception as e:
        return f"AI Logic Error: {e}"
