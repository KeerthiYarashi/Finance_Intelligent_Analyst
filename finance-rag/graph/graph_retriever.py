import logging
import re
from typing import Dict, Any, List
from graph.neo4j_client import Neo4jClient
from orchestration.company_memory import CompanyMemory

logger = logging.getLogger(__name__)

class GraphRetriever:
    def __init__(self, neo4j: Neo4jClient, graph_namespace: str = None):
        self.neo4j = neo4j
        self.graph_namespace = graph_namespace
        # We reuse the lightweight deterministic extractors from CompanyMemory for now
        self.extractor = CompanyMemory(None) # db not needed for pure extraction

    def retrieve(self, workspace_id: str, company_id: str, query: str, analysis: Dict[str, Any], top_k: int = 10) -> List[Dict[str, Any]]:
        if not self.neo4j.is_available():
            if self.graph_namespace:
                raise RuntimeError('Experimental graph connection lost')
            logger.info("Graph Retriever: Neo4j unavailable. Returning empty.")
            return []

        # 1. Extract context deterministically
        metrics = self.extractor._extract_metrics(query)
        periods = self._graph_period_aliases(self.extractor._extract_periods(query))

        # 2. Match to a deterministic graph retrieval pattern
        if len(metrics) > 0 and len(periods) > 0:
            return self._retrieve_metric_periods(workspace_id, company_id, metrics, periods, top_k)
        elif len(metrics) > 0:
            return self._retrieve_metric_only(workspace_id, company_id, metrics, top_k)
        elif len(periods) > 0:
            return self._retrieve_period_only(workspace_id, company_id, periods, top_k)
        
        # If no explicit metrics/periods, we could attempt entity extraction, 
        # but for Phase 20 we do not fallback to arbitrary LLM cypher generation.
        logger.info("Graph Retriever: No structured graph pattern matched. Returning empty.")
        return []

    @staticmethod
    def _graph_period_aliases(periods):
        # Keep existing nodes intact: legacy builders stored "Q1 FY26", while
        # shared query analysis now emits "FY26Q1". Match equivalent quarters
        # without broadening a quarterly request to the entire fiscal year.
        aliases = set(periods)
        for period in periods:
            match = re.fullmatch(r'FY(\d{2})Q([1-4])', period)
            if not match:
                continue
            year, quarter = match.groups()
            for fiscal_year in ('FY' + year, 'FY20' + year):
                for separator in ('', ' ', '_', '-'):
                    for value in (f'{fiscal_year}{separator}Q{quarter}',
                                  f'Q{quarter}{separator}{fiscal_year}'):
                        aliases.update((value, value.lower()))
        return sorted(aliases)

    def _retrieve_metric_periods(self, workspace_id: str, company_id: str, metrics: List[str], periods: List[str], top_k: int) -> List[Dict[str, Any]]:
        cypher = """
        MATCH (c:Company {workspace_id: $ws, company_id: $co})
        MATCH (c)-[:HAS_FACT]->(f:FinancialFact)-[:SUPPORTED_BY]->(e:Evidence)-[:FROM_DOCUMENT]->(d:Document)
        WHERE f.metric IN $metrics AND f.period IN $periods
        RETURN e.evidence_id AS evidence_id, d.document_id AS document_id, f.metric AS metric, f.period AS period
        LIMIT $limit
        """
        params = {
            "ws": workspace_id,
            "co": company_id,
            "metrics": metrics,
            "periods": periods,
            "limit": top_k
        }
        return self._execute_and_format(cypher, params, "metric_period_pattern")

    def _retrieve_metric_only(self, workspace_id: str, company_id: str, metrics: List[str], top_k: int) -> List[Dict[str, Any]]:
        cypher = """
        MATCH (c:Company {workspace_id: $ws, company_id: $co})
        MATCH (c)-[:HAS_FACT]->(f:FinancialFact)-[:SUPPORTED_BY]->(e:Evidence)-[:FROM_DOCUMENT]->(d:Document)
        WHERE f.metric IN $metrics
        RETURN e.evidence_id AS evidence_id, d.document_id AS document_id, f.metric AS metric, f.period AS period
        LIMIT $limit
        """
        params = {
            "ws": workspace_id,
            "co": company_id,
            "metrics": metrics,
            "limit": top_k
        }
        return self._execute_and_format(cypher, params, "metric_pattern")

    def _retrieve_period_only(self, workspace_id: str, company_id: str, periods: List[str], top_k: int) -> List[Dict[str, Any]]:
        cypher = """
        MATCH (c:Company {workspace_id: $ws, company_id: $co})
        MATCH (c)-[:HAS_FACT]->(f:FinancialFact)-[:SUPPORTED_BY]->(e:Evidence)-[:FROM_DOCUMENT]->(d:Document)
        WHERE f.period IN $periods
        RETURN e.evidence_id AS evidence_id, d.document_id AS document_id, f.metric AS metric, f.period AS period
        LIMIT $limit
        """
        params = {
            "ws": workspace_id,
            "co": company_id,
            "periods": periods,
            "limit": top_k
        }
        return self._execute_and_format(cypher, params, "period_pattern")

    def _execute_and_format(self, cypher: str, params: Dict[str, Any], pattern: str) -> List[Dict[str, Any]]:
        if self.graph_namespace:
            from graph.llm_experiment import strict_query
            # Disjoint labels protect the live graph from both reads and writes.
            for label in ('Company', 'FinancialFact', 'Evidence', 'Document'):
                cypher = cypher.replace(':' + label, ':LLM' + label)
            cypher = cypher.replace('company_id: $co}', 'company_id: $co, graph_namespace: $graph_namespace}')
            params = {**params, 'graph_namespace': self.graph_namespace}
            results = strict_query(self.neo4j, cypher, params)
        else:
            results = self.neo4j.execute_query(cypher, params)
        candidates = []
        for r in results:
            evidence_id = r.get("evidence_id")
            if not evidence_id:
                logger.warning("Graph result missing evidence_id; skipping candidate.")
                continue
            candidates.append({
                "evidence_id": evidence_id,
                "document_id": r.get("document_id"),
                "company_id": params.get("co"),
                "workspace_id": params.get("ws"),
                "graph_path": [
                    params.get("co", ""),
                    r.get("metric", ""),
                    r.get("period", ""),
                    f"Evidence {evidence_id}"
                ],
                "graph_hops": 3,
                "retrieval_source": "graph"
            })
        logger.info(f"Graph Retriever ({pattern}): Found {len(candidates)} candidates.")
        return candidates
