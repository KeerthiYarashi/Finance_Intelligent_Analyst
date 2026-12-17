"""Connection health policy: bounded probes, failure backoff and recovery."""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'finance-rag'))
from graph.neo4j_client import Neo4jClient
from neo4j.exceptions import ServiceUnavailable


class Neo4jHealthTests(unittest.TestCase):
    def setUp(self):
        self.factory = patch('graph.neo4j_client.GraphDatabase.driver').start()
        self.addCleanup(patch.stopall)
        self.driver = self.factory.return_value
        self.clock = patch('graph.neo4j_client.time.monotonic', return_value=100.0).start()
        self.client = Neo4jClient()

    def test_driver_has_bounded_connection_configuration(self):
        options = self.factory.call_args.kwargs
        self.assertEqual(options['connection_timeout'], 1.0)
        self.assertEqual(options['connection_acquisition_timeout'], 1.0)

    def test_success_avoids_duplicate_probe_but_still_executes_query(self):
        record = MagicMock()
        record.data.return_value = {'evidence_id': 'e1'}
        session = self.driver.session.return_value.__enter__.return_value
        session.run.return_value = [record]
        self.assertTrue(self.client.is_available())
        self.assertEqual(self.client.execute_query('RETURN 1'), [{'evidence_id': 'e1'}])
        self.driver.verify_connectivity.assert_called_once()
        session.run.assert_called_once_with('RETURN 1', {})

    def test_failed_probe_skips_query_and_recovers_after_ttl(self):
        self.driver.verify_connectivity.side_effect = [ServiceUnavailable('offline'), None]
        self.assertFalse(self.client.is_available())
        self.assertEqual(self.client.execute_query('RETURN 1'), [])
        self.driver.session.assert_not_called()
        self.clock.return_value = 105.0
        self.assertTrue(self.client.is_available())
        self.assertEqual(self.driver.verify_connectivity.call_count, 2)

    def test_positive_health_expires(self):
        self.assertTrue(self.client.is_available())
        self.clock.return_value = 106.0
        self.driver.verify_connectivity.side_effect = ServiceUnavailable('offline')
        self.assertFalse(self.client.is_available())

    def test_query_connection_failure_invalidates_positive_health(self):
        session = self.driver.session.return_value.__enter__.return_value
        session.run.side_effect = ServiceUnavailable('lost connection')
        self.assertEqual(self.client.execute_query('RETURN 1'), [])
        self.assertFalse(self.client.is_available())
        self.driver.verify_connectivity.assert_called_once()

    def test_concurrent_requests_share_failed_probe(self):
        self.driver.verify_connectivity.side_effect = ServiceUnavailable('offline')
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(lambda _: self.client.is_available(), range(20))), [False]*20)
        self.driver.verify_connectivity.assert_called_once()

    def test_closed_client_cannot_reuse_positive_health(self):
        self.assertTrue(self.client.is_available())
        self.client.close()
        self.assertFalse(self.client.is_available())
        self.driver.close.assert_called_once()

    def test_invalid_configuration_rejected(self):
        with self.assertRaises(ValueError):
            Neo4jClient(connection_timeout=0)
        with self.assertRaises(ValueError):
            Neo4jClient(health_ttl=-1)


if __name__ == '__main__':
    unittest.main()
