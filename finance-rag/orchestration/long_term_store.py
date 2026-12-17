"""LangGraph PostgresStore for tenant-scoped document references and verified facts."""
import atexit
import hashlib
import json
import logging
import threading
import time
from contextlib import ExitStack

from langgraph.store.base import PutOp
from langgraph.store.postgres import PostgresStore
from orchestration.document_scope import requested_filenames
from orchestration.fiscal_periods import extract_fiscal_periods

logger = logging.getLogger(__name__)


class FinancialLongTermStore:
    def __init__(self, db_url=None, *, store=None):
        self.db_url = db_url
        self._store = store
        self._stack = ExitStack()
        self._lock = threading.RLock()
        self._catalog_synced = {}
        self._retry_after = 0
        atexit.register(self.close)

    @staticmethod
    def namespace(workspace_id, company_id, kind):
        if not workspace_id or not company_id or kind not in ('documents', 'facts'):
            raise ValueError('A workspace, company and supported memory kind are required.')
        # Components are encoded so user-supplied dots cannot change namespaces.
        encode = lambda value: str(value).encode('utf-8').hex()
        return ('finance', encode(workspace_id), encode(company_id), kind)

    def get_store(self):
        with self._lock:
            if self._store is not None:
                return self._store
            if not self.db_url or time.monotonic() < self._retry_after:
                return None
            stack = ExitStack()
            try:
                store = stack.enter_context(PostgresStore.from_conn_string(self.db_url, pool_config={
                    'min_size': 1, 'max_size': 4, 'timeout': 15,
                    'kwargs': {'connect_timeout': 10, 'options': '-c statement_timeout=20000'}}))
                store.setup()
                self._stack = stack
                self._store = store
                return store
            except Exception:
                stack.close()
                self._retry_after = time.monotonic() + 30
                logger.warning('LangGraph PostgresStore unavailable; retaining source retrieval.', exc_info=True)
                return None

    def close(self):
        with self._lock:
            self._stack.close()
            self._store = None

    def _required_store(self):
        store = self.get_store()
        if store is None:
            raise RuntimeError('LangGraph PostgresStore is unavailable.')
        return store

    def _values(self, namespace):
        store = self._required_store()
        offset = 0
        while True:
            page = store.search(namespace, limit=100, offset=offset)
            for item in page:
                yield item.value
            if len(page) < 100:
                break
            offset += len(page)

    def remember_document(self, document):
        ws, co = document['workspace_id'], document['company_id']
        record = {key: document.get(key) for key in (
            'document_id', 'workspace_id', 'company_id', 'source_file', 'source_type', 'source_hash')}
        record['periods'] = sorted(extract_fiscal_periods(str(record['source_file']) + ' ' + str(record['document_id'])))
        self._required_store().put(self.namespace(ws, co, 'documents'), record['document_id'], record, index=False)

    def sync_documents(self, db, workspace_id, company_id, *, force=False):
        scope = (workspace_id, company_id)
        if not force and time.monotonic() - self._catalog_synced.get(scope, -1000) < 60:
            return
        with db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute('SELECT document_id,workspace_id,company_id,source_file,source_type,source_hash '
                            'FROM documents WHERE workspace_id=%s AND company_id=%s', (workspace_id, company_id))
                documents = cur.fetchall()
        operations = []
        for document in documents:
            record = dict(document)
            record['periods'] = sorted(extract_fiscal_periods(record['source_file'] + ' ' + record['document_id']))
            operations.append(PutOp(self.namespace(workspace_id, company_id, 'documents'), record['document_id'], record, index=False))
        if operations:
            self._required_store().batch(operations)
        self._catalog_synced[scope] = time.monotonic()

    def find_documents(self, db, workspace_id, company_id, query):
        from orchestration.document_scope import is_comparison_request
        names = requested_filenames(query)
        periods = extract_fiscal_periods(query)
        if not names and not periods:
            return []
        self.sync_documents(db, workspace_id, company_id)
        records = []
        for record in self._values(self.namespace(workspace_id, company_id, 'documents')):
            if record.get('workspace_id') != workspace_id or record.get('company_id') != company_id:
                continue
            period_match = any(
                p == available or ('Q' not in p and available.startswith(p))
                for p in periods for available in record.get('periods', []))
            if names and record.get('source_file', '').lower() not in names and not (
                    is_comparison_request(query) and period_match):
                continue
            if not names and periods and not period_match:
                continue
            # A stored reference must still identify a current source document.
            current = db.get_document(record['document_id'])
            if (not current or current.get('workspace_id') != workspace_id or current.get('company_id') != company_id
                    or current.get('source_hash') != record.get('source_hash')
                    or current.get('source_file') != record.get('source_file')):
                continue
            records.append(record)
        return records

    def remember_fact(self, workspace_id, company_id, record):
        # Only CompanyMemory's admission path may call this with current evidence.
        metadata = record.get('metadata') or {}
        from orchestration.financial_facts import FACT_POLICY_VERSION
        if (not isinstance(metadata, dict) or metadata.get('admission_policy') != FACT_POLICY_VERSION
                or not record.get('source_hashes') or not record.get('source_evidence_ids')):
            raise ValueError('Only admitted source-bound facts may enter long-term memory.')
        value = {**record, 'workspace_id': workspace_id, 'company_id': company_id}
        identity = json.dumps([record['metric'], record['period'], record.get('entity', '')])
        key = hashlib.sha256(identity.encode()).hexdigest()
        self._required_store().put(self.namespace(workspace_id, company_id, 'facts'), key, value, index=False)

    def find_facts(self, workspace_id, company_id, metrics, periods):
        wanted = set().union(*(extract_fiscal_periods(p) for p in periods)) if periods else set()
        records = []
        for record in self._values(self.namespace(workspace_id, company_id, 'facts')):
            if record.get('workspace_id') != workspace_id or record.get('company_id') != company_id:
                continue
            if metrics and record.get('metric') not in metrics:
                continue
            if wanted and not wanted.intersection(extract_fiscal_periods(record.get('period', ''))):
                continue
            records.append(record)
        return records


_instances = {}
_instances_lock = threading.Lock()


def get_long_term_store(db):
    with _instances_lock:
        if db.db_url not in _instances:
            _instances[db.db_url] = FinancialLongTermStore(db.db_url)
        return _instances[db.db_url]
