import os
import logging
import threading
import time
from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable, SessionExpired

logger = logging.getLogger(__name__)

class Neo4jClient:
    def __init__(self, uri=None, user=None, password=None, *,
                 connection_timeout=1.0, health_ttl=5.0):
        if connection_timeout <= 0 or health_ttl < 0:
            raise ValueError('Connection timeout must be positive; health TTL must be nonnegative')
        self.connection_timeout = connection_timeout
        self.health_ttl = health_ttl
        self._health_lock = threading.Lock()
        self._health = False
        self._health_until = 0.0
        self.uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = user or os.getenv("NEO4J_USER", "neo4j")
        self.password = password or os.getenv("NEO4J_PASSWORD", "password")
        self.driver = None
        self._connect()

    def _connect(self):
        try:
            self.driver = GraphDatabase.driver(
                self.uri, auth=(self.user, self.password),
                connection_timeout=self.connection_timeout,
                connection_acquisition_timeout=self.connection_timeout)
            logger.info("Initialized Neo4j driver.")
        except Exception as e:
            logger.warning(f"Failed to initialize Neo4j driver at {self.uri}: {e}")
            self.driver = None

    def close(self):
        with self._health_lock:
            if self.driver:
                self.driver.close()
            self.driver = None
            self._health = False
            self._health_until = 0.0

    def is_available(self):
        # Serialize probes so concurrent requests do not each pay a failed connection.
        # Both successful and failed health results expire, allowing recovery.
        with self._health_lock:
            if not self.driver:
                return False
            if time.monotonic() < self._health_until:
                return self._health
            try:
                self.driver.verify_connectivity()
                self._health = True
            except Exception:
                self._health = False
            self._health_until = time.monotonic() + self.health_ttl
            return self._health

    def execute_query(self, query, parameters=None):
        if not self.is_available():
            logger.warning("Neo4j is not available. Skipping graph query.")
            return []
        
        try:
            with self.driver.session() as session:
                result = session.run(query, parameters or {})
                return [record.data() for record in result]
        except Exception as e:
            if isinstance(e, (ServiceUnavailable, SessionExpired)):
                with self._health_lock:
                    self._health = False
                    self._health_until = time.monotonic() + self.health_ttl
            logger.error(f"Error executing Neo4j query: {e}")
            return []
