import os
import logging
from neo4j import GraphDatabase

logger = logging.getLogger(__name__)

class Neo4jClient:
    def __init__(self, uri=None, user=None, password=None):
        self.uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = user or os.getenv("NEO4J_USER", "neo4j")
        self.password = password or os.getenv("NEO4J_PASSWORD", "password")
        self.driver = None
        self._connect()

    def _connect(self):
        try:
            self.driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
            # Optional: disable connectivity check to not block if neo4j is completely missing, 
            # or wrap in short timeout.
            # self.driver.verify_connectivity()
            logger.info("Initialized Neo4j driver.")
        except Exception as e:
            logger.warning(f"Failed to initialize Neo4j driver at {self.uri}: {e}")
            self.driver = None

    def close(self):
        if self.driver:
            self.driver.close()

    def is_available(self):
        if not self.driver:
            return False
        try:
            self.driver.verify_connectivity()
            return True
        except Exception:
            return False

    def execute_query(self, query, parameters=None):
        if not self.is_available():
            logger.warning("Neo4j is not available. Skipping graph query.")
            return []
        
        try:
            with self.driver.session() as session:
                result = session.run(query, parameters or {})
                return [record.data() for record in result]
        except Exception as e:
            logger.error(f"Error executing Neo4j query: {e}")
            return []
