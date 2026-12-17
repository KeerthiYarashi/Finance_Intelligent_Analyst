import os
import re
import json
import uuid
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class CompanyMemoryRecord:
    def __init__(self,
                 memory_id: str,
                 workspace_id: str,
                 company_id: str,
                 memory_type: str,
                 metric: str,
                 period: str,
                 source_evidence_ids: List[str],
                 value: str = "",
                 entity: str = "",
                 period_type: str = "fiscal",
                 normalized_value: float = None,
                 unit: str = "",
                 currency: str = "",
                 source_document_ids: List[str] = None,
                 source_hashes: List[str] = None,
                 confidence: float = 1.0,
                 metadata: Dict[str, Any] = None):
        self.memory_id = memory_id
        self.workspace_id = workspace_id
        self.company_id = company_id
        self.memory_type = memory_type
        self.metric = metric
        self.period = period
        self.source_evidence_ids = source_evidence_ids
        self.value = value
        self.entity = entity
        self.period_type = period_type
        self.normalized_value = normalized_value
        self.unit = unit
        self.currency = currency
        self.source_document_ids = source_document_ids or []
        self.source_hashes = source_hashes or []
        self.confidence = confidence
        self.metadata = metadata or {}
        
    def to_dict(self):
        return {
            "memory_id": self.memory_id,
            "workspace_id": self.workspace_id,
            "company_id": self.company_id,
            "memory_type": self.memory_type,
            "metric": self.metric,
            "period": self.period,
            "source_evidence_ids": self.source_evidence_ids,
            "value": self.value,
            "entity": self.entity,
            "period_type": self.period_type,
            "normalized_value": self.normalized_value,
            "unit": self.unit,
            "currency": self.currency,
            "source_document_ids": self.source_document_ids,
            "source_hashes": self.source_hashes,
            "confidence": self.confidence,
            "metadata": self.metadata
        }

class CompanyMemory:
    def __init__(self, db):
        self.db = db
        # Basic metric/period extraction to identify relevance
        self._period_regex = re.compile(r'\b(FY\d{2,4}|Q[1-4]\s*FY\d{2,4}|20\d{2})\b', re.IGNORECASE)
        self._metric_regex = re.compile(r'\b(revenue|profit|margin|eps|income|expenses?|cash\s*flow)\b', re.IGNORECASE)

    def _extract_metrics(self, query: str) -> List[str]:
        from orchestration.financial_facts import metrics
        return sorted(set(metrics(query)) | {m.lower() for m in self._metric_regex.findall(query)})
        
    def _extract_periods(self, query: str) -> List[str]:
        from orchestration.fiscal_periods import extract_fiscal_periods
        periods = sorted(extract_fiscal_periods(query))
        if not periods:
            periods = sorted(set(re.findall(r'\b20\d{2}\b', query)))
        
        # Simple range expansion for FY years
        if len(periods) == 2 and periods[0].startswith("FY") and periods[1].startswith("FY"):
            try:
                start = int(periods[0][2:])
                end = int(periods[1][2:])
                if start < end and end - start <= 10: # Reasonable limit to avoid blowing up
                    expanded = [f"FY{y}" for y in range(start, end + 1)]
                    return sorted(list(set(periods + expanded)))
            except ValueError:
                pass
                
        return periods

    def get_relevant_memory(self, workspace_id: str, company_id: str, query: str) -> Dict[str, Any]:
        """
        Identify persistent company-level memory records that are relevant to the query.
        """
        metrics = self._extract_metrics(query)
        periods = self._extract_periods(query)
        
        # In a multi-year trend query like "over the last four fiscal years", periods might not be explicitly matched 
        # by standard regex, but let's assume we handle explicit periods for now.
        
        if not metrics and not periods:
            return {"hit": False, "records": []}

        # Query the database
        conn = self.db.get_connection()
        cur = conn.cursor()
        
        records = []
        try:
            if metrics and periods:
                cur.execute("""
                    SELECT memory_id, memory_type, metric, period, value, source_evidence_ids, source_document_ids
                    FROM company_memory
                    WHERE workspace_id = %s AND company_id = %s
                      AND metric = ANY(%s) AND period = ANY(%s)
                """, (workspace_id, company_id, metrics, periods))
            elif metrics:
                cur.execute("""
                    SELECT memory_id, memory_type, metric, period, value, source_evidence_ids, source_document_ids
                    FROM company_memory
                    WHERE workspace_id = %s AND company_id = %s
                      AND metric = ANY(%s)
                """, (workspace_id, company_id, metrics))
            else:
                cur.execute("""
                    SELECT memory_id, memory_type, metric, period, value, source_evidence_ids, source_document_ids
                    FROM company_memory
                    WHERE workspace_id = %s AND company_id = %s
                      AND period = ANY(%s)
                """, (workspace_id, company_id, periods))
                
            rows = cur.fetchall()
            for row in rows:
                if isinstance(row, dict):
                    values = {
                        "memory_id": row.get("memory_id"),
                        "memory_type": row.get("memory_type"),
                        "metric": row.get("metric"),
                        "period": row.get("period"),
                        "value": row.get("value"),
                        "source_evidence_ids": row.get("source_evidence_ids"),
                        "source_document_ids": row.get("source_document_ids"),
                    }
                else:
                    values = {
                        "memory_id": row[0],
                        "memory_type": row[1],
                        "metric": row[2],
                        "period": row[3],
                        "value": row[4],
                        "source_evidence_ids": row[5],
                        "source_document_ids": row[6],
                    }
                records.append({
                    "memory_id": values["memory_id"],
                    "memory_type": values["memory_type"],
                    "metric": values["metric"],
                    "period": values["period"],
                    "value": values["value"],
                    "source_evidence_ids": self._ids(values["source_evidence_ids"]),
                    "source_document_ids": self._ids(values["source_document_ids"])
                })
        except Exception as e:
            logger.error(f"Error retrieving company memory: {e}")
            import traceback
            traceback.print_exc()
        finally:
            cur.close()
            conn.close()
            
        if not records:
            return {"hit": False, "records": []}
            
        return {
            "hit": True,
            "records": records
        }

    def check_admission(self, workspace_id, company_id, query, result):
        """Return an evidence-bound receipt; never trust a caller's PASS alone."""
        from orchestration.financial_facts import (
            facts, metrics, same_fact, same_quantity, quantities, source_facts,
            source_hash, FACT_POLICY_VERSION)
        from orchestration.fiscal_periods import extract_fiscal_periods
        from orchestration.semantic_cache import is_refusal

        def reject(reason):
            return {'accepted': False, 'reason': reason, 'policy': FACT_POLICY_VERSION}

        if (result.get('error') or result.get('abstained')
                or (result.get('abstention') or {}).get('abstained')):
            return reject('ERROR_OR_ABSTENTION')
        if (result.get('validation') or {}).get('status') != 'PASS':
            return reject('VALIDATION_NOT_PASS')
        answer = result.get('answer') or ''
        if is_refusal(answer) or re.search(r'\b(?:abstain|uncertain)\b', answer, re.I):
            return reject('REFUSAL_OR_UNCERTAINTY')
        if result.get('calculation'):
            return reject('DERIVED_FACT_NOT_SUPPORTED')
        if re.search(r'\b(growth|change|difference|increase|decrease|forecast|estimate)\b', query, re.I):
            return reject('MEASUREMENT_BASIS_NOT_SUPPORTED')
        requested_metrics, periods = metrics(query), extract_fiscal_periods(query)
        if len(requested_metrics) != 1 or len(periods) != 1:
            return reject('AMBIGUOUS_QUERY_FACT')
        period = next(iter(periods))
        claims = facts(answer, period)
        if len(claims) != 1 or claims[0]['metric'] != requested_metrics[0] or claims[0]['period'] != period:
            return reject('AMBIGUOUS_OR_MISMATCHED_ANSWER_FACT')
        claim = claims[0]
        # Do not store answers containing other quantities that were not verified.
        answer_quantities = quantities(answer)
        if claim['metric'] == 'earnings per share':
            answer_quantities = [{**q, 'unit': 'per_share'} for q in answer_quantities]
        if any(not same_quantity(q, claim['quantity']) for q in answer_quantities):
            return reject('ADDITIONAL_UNVERIFIED_QUANTITY')
        sources = result.get('sources') or []
        if not sources:
            return reject('NO_PROVENANCE')
        evidence_ids = sorted({eid for src in sources for eid in self._ids(src.get('evidence_ids'))})
        if not evidence_ids:
            return reject('NO_PROVENANCE')
        try:
            fresh = self.db.get_chunks_by_evidence_ids(workspace_id, company_id, evidence_ids)
        except Exception:
            logger.warning('Memory admission cannot verify stored evidence', exc_info=True)
            return reject('EVIDENCE_UNAVAILABLE')
        by_id = {c.get('chunk_id'): c for c in fresh}
        support = []
        for supplied in sources:
            current = by_id.get(supplied.get('chunk_id'))
            if not current or not supplied.get('content'):
                continue
            if current.get('workspace_id') != workspace_id or current.get('company_id') != company_id:
                continue
            if (current.get('document_id') != supplied.get('document_id')
                    or current.get('content') != supplied['content']):
                continue
            allowed_docs = (result.get('analysis') or {}).get('document_ids')
            if allowed_docs is not None and current['document_id'] not in allowed_docs:
                continue
            supplied_ids = set(self._ids(supplied.get('evidence_ids')))
            stored_ids = set(self._ids(current.get('evidence_ids')))
            if not supplied_ids or not supplied_ids.issubset(stored_ids):
                continue
            if any(same_fact(claim, fact) for fact in source_facts(current)):
                support.append(current)
        if not support:
            return reject('NO_CURRENT_MATCHING_FACT')
        return {'accepted': True, 'reason': 'VERIFIED_EXPLICIT_FACT', 'policy': FACT_POLICY_VERSION,
                'fact': claim, 'sources': support,
                'source_hashes': [source_hash(src) for src in support]}

    @staticmethod
    def _ids(value):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (ValueError, TypeError):
                return []
        if not isinstance(value, (list, tuple, set)):
            return []
        return sorted({v for v in (value or []) if isinstance(v, str) and v})

    def admit(self, workspace_id: str, company_id: str, query: str, validated_result: Dict[str, Any]) -> bool:
        receipt = self.check_admission(workspace_id, company_id, query, validated_result)
        if not receipt['accepted']:
            logger.info('Company memory admission rejected: %s', receipt['reason'])
            return False
        fact, support = receipt['fact'], receipt['sources']
        quantity = fact['quantity']
        evidence_ids = sorted({eid for src in support for eid in self._ids(src.get('evidence_ids'))})
        document_ids = sorted({src['document_id'] for src in support})
        metadata = {'admission_policy': receipt['policy'], 'reason': receipt['reason'],
                    'verified_fact': fact, 'source_chunk_ids': [s['chunk_id'] for s in support]}
        conn = self.db.get_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                INSERT INTO company_memory
                (memory_id, workspace_id, company_id, memory_type, metric, period,
                 source_evidence_ids, source_document_ids, value, confidence,
                 normalized_value, unit, currency, source_hashes, metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (workspace_id, company_id, metric, period, COALESCE(entity, ''))
                DO NOTHING RETURNING memory_id;
            """, (f'mem_{uuid.uuid4().hex[:12]}', workspace_id, company_id, 'PERIOD_VALUE',
                  fact['metric'], fact['period'], json.dumps(evidence_ids), json.dumps(document_ids),
                  quantity['raw'][:255], 1.0, float(quantity['value']), quantity['unit'], quantity['currency'],
                  json.dumps(receipt['source_hashes']), json.dumps(metadata)))
            inserted = cur.fetchone()
            conn.commit()
            return bool(inserted)
        except Exception:
            conn.rollback()
            logger.exception('Company memory write failed')
            return False
        finally:
            cur.close()
            conn.close()
