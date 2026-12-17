import os
import sys

# Ensure the parent directory is in the path to import V1 modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from orchestration.query_orchestrator import QueryOrchestrator

# Singleton instance of the orchestrator to avoid reloading models/connections per request
_orchestrator_instance = None

def get_orchestrator() -> QueryOrchestrator:
    global _orchestrator_instance
    if _orchestrator_instance is None:
        _orchestrator_instance = QueryOrchestrator()
    return _orchestrator_instance
