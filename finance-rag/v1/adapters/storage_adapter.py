import os
import sys

# Ensure the parent directory is in the path to import V1 modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from storage.postgres import PostgresStorage

_storage_instance = None

def get_storage() -> PostgresStorage:
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = PostgresStorage()
    return _storage_instance
