"""
Profile Manager module.
Handles creation, reading, updating, and deletion of user profiles and global settings in MongoDB.
"""
import uuid
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError
from cryptography.fernet import Fernet
from src.utils.config import get_encryption_key

class SettingsManager:
    """Manages global settings (like PAT) in the MongoDB `settings` collection."""
    
    def __init__(self, db_client):
        self.db = db_client['github_sync_app']
        self.collection = self.db['settings']
        self.fernet = Fernet(get_encryption_key())
        
    def _encrypt(self, plain_text):
        if not plain_text:
            return ""
        return self.fernet.encrypt(plain_text.encode('utf-8')).decode('utf-8')
        
    def _decrypt(self, cipher_text):
        if not cipher_text:
            return ""
        try:
            return self.fernet.decrypt(cipher_text.encode('utf-8')).decode('utf-8')
        except Exception:
            return ""

    def save_global_pat(self, pat_token):
        """Encrypts and stores the Global PAT."""
        encrypted_pat = self._encrypt(pat_token)
        # We only store one settings document with _id: "global"
        self.collection.update_one(
            {"_id": "global"},
            {"$set": {"pat_token": encrypted_pat}},
            upsert=True
        )

    def get_global_pat(self):
        """Retrieves and decrypts the Global PAT."""
        doc = self.collection.find_one({"_id": "global"})
        if not doc or "pat_token" not in doc:
            return ""
        return self._decrypt(doc["pat_token"])
        
    def remove_global_pat(self):
        """Removes the Global PAT entirely."""
        self.collection.update_one(
            {"_id": "global"},
            {"$unset": {"pat_token": ""}}
        )


class ProfileManager:
    """Manages multi-account profiles in the MongoDB `profiles` collection."""
    
    def __init__(self):
        try:
            # Connect to local MongoDB instance. Timeout quickly if it's down so UI doesn't hang.
            self.client = MongoClient('mongodb://localhost:27017/', serverSelectionTimeoutMS=2000)
            self.client.server_info() # Force connection check
            
            self.db = self.client['github_sync_app']
            self.collection = self.db['profiles']
            self.settings = SettingsManager(self.client)
            
        except ServerSelectionTimeoutError as e:
            raise ConnectionError("Make sure your local MongoDB server is running on localhost:27017") from e

    def add_profile(self, name, local_folder, github_repo, author_name="", author_email=""):
        """Creates a new profile in MongoDB."""
        profile = {
            "_id": str(uuid.uuid4()),  # Map to _id for simplicity
            "name": name,
            "local_folder": local_folder,
            "github_repo": github_repo,
            "author_name": author_name,
            "author_email": author_email
        }
        self.collection.insert_one(profile)
        # Return mapped format string for UI
        return self._format_profile(profile)

    def update_profile(self, profile_id, **kwargs):
        """Updates an existing profile by ID."""
        if "_id" in kwargs:
            del kwargs["_id"] # Prevent changing primary key
            
        if not kwargs:
            return self.get_profile(profile_id)
            
        self.collection.update_one(
            {"_id": profile_id},
            {"$set": kwargs}
        )
        return self.get_profile(profile_id)

    def delete_profile(self, profile_id):
        """Removes a profile by ID."""
        self.collection.delete_one({"_id": profile_id})

    def get_profile(self, profile_id):
        """Retrieves a single profile by ID."""
        doc = self.collection.find_one({"_id": profile_id})
        return self._format_profile(doc) if doc else None
        
    def get_all_profiles(self):
        """Returns all profiles."""
        cursor = self.collection.find()
        return [self._format_profile(doc) for doc in cursor]

    def _format_profile(self, doc):
        """Helper to map MongoDB _id to standard 'id' for the UI layer."""
        if not doc:
            return None
        formatted = dict(doc)
        formatted["id"] = formatted.pop("_id", None)
        return formatted
