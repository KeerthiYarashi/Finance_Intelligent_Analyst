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
        return list(set(m.lower() for m in self._metric_regex.findall(query)))
        
    def _extract_periods(self, query: str) -> List[str]:
        periods = sorted(list(set(p.upper() for p in self._period_regex.findall(query))))
        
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
                    "source_evidence_ids": values["source_evidence_ids"],
                    "source_document_ids": values["source_document_ids"]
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

    def admit(self, workspace_id: str, company_id: str, query: str, validated_result: Dict[str, Any]) -> bool:
        """
        Conservatively admit validated results into long-term company memory.
        Must have evidence, correct workspace/company, and pass validation.
        """
        # Reject ABSTAIN and UNCERTAIN
        answer = validated_result.get("answer", "")
        if "ABSTAIN" in answer or "UNCERTAIN" in answer:
            return False
            
        if validated_result.get("error"):
            return False
            
        # Extract provenance
        sources = validated_result.get("sources", [])
        if not sources:
            return False
            
        evidence_ids = []
        document_ids = []
        for s in sources:
            evidence_ids.extend(s.get("evidence_ids", []))
            if "document_id" in s:
                document_ids.append(s["document_id"])
                
        if not evidence_ids:
            return False
            
        # Extract metrics and periods to know what we are storing
        # We only store if we can clearly identify the metric and period it belongs to
        metrics = self._extract_metrics(query)
        periods = self._extract_periods(query)
        
        # If it's a trend or multi-period query, we would need structured extraction. 
        # For Phase 19, we store simple PERIOD_VALUE facts if 1 metric and 1 period are matched.
        # This keeps admission extremely conservative and structured.
        if len(metrics) != 1 or len(periods) != 1:
            return False
            
        metric = metrics[0]
        period = periods[0]
        
        # Attempt to insert, handle duplicate conflicts gracefully (upsert or ignore depending on rules)
        # Rule 12: Do not blindly create another independent memory record.
        # Rule 13: Preserve provenance. If conflicting, do not silently overwrite.
        # We use ON CONFLICT DO NOTHING to avoid overwriting existing provenance silently.
        
        mem_id = f"mem_{uuid.uuid4().hex[:12]}"
        
        conn = self.db.get_connection()
        cur = conn.cursor()
        try:
            # We use metric, period, COALESCE(entity, '') as uniqueness constraint
            cur.execute("""
                INSERT INTO company_memory 
                (memory_id, workspace_id, company_id, memory_type, metric, period, 
                 source_evidence_ids, source_document_ids, value, confidence)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (workspace_id, company_id, metric, period, COALESCE(entity, ''))
                DO NOTHING
                RETURNING memory_id;
            """, (mem_id, workspace_id, company_id, "PERIOD_VALUE", metric, period, 
                  json.dumps(list(set(evidence_ids))), json.dumps(list(set(document_ids))), 
                  answer[:255], 1.0)) # we store the answer text as value temporarily (limit 255)
            inserted = cur.fetchone()
            conn.commit()
            if inserted:
                inserted_id = (
                    inserted.get("memory_id")
                    if isinstance(inserted, dict)
                    else inserted[0]
                )
                logger.info(
                    f"Admitted long-term memory {inserted_id} for "
                    f"{company_id} - {metric} {period}"
                )
                return True
            else:
                logger.info(f"Memory admission skipped for {company_id} - {metric} {period} (Conflict/Duplicate)")
                return False
        except Exception as e:
            conn.rollback()
            logger.error(f"Error admitting company memory: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            cur.close()
            conn.close()
