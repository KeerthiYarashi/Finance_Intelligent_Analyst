import logging
from typing import Dict, Any, List
from graph.neo4j_client import Neo4jClient
from storage.postgres import PostgresStorage

logger = logging.getLogger(__name__)

class GraphBuilder:
    def __init__(self, db: PostgresStorage, neo4j: Neo4jClient):
        self.db = db
        self.neo4j = neo4j

    def build_graph(self):
        if not self.neo4j.is_available():
            logger.warning("Neo4j is not available. Skipping graph build.")
            return False

        logger.info("Starting deterministic graph build from PostgreSQL...")
        
        # We need constraints for idempotency and performance
        self._create_constraints()
        
        self._build_documents_and_evidence()
        self._build_company_memory()
        
        logger.info("Graph build complete.")
        return True

    def _create_constraints(self):
        # We use Neo4j MERGE, which requires unique constraints for efficiency.
        # But Neo4j Community Edition only allows one property per unique constraint.
        # We'll use id as the unique property.
        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Company) REQUIRE c.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (m:Metric) REQUIRE m.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (p:Period) REQUIRE p.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (f:FinancialFact) REQUIRE f.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (e:Evidence) REQUIRE e.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (d:Document) REQUIRE d.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (s:Section) REQUIRE s.id IS UNIQUE",
        ]
        for q in constraints:
            self.neo4j.execute_query(q)

    def _build_documents_and_evidence(self):
        evidence_list = self.db.get_evidence_with_documents()
        
        cypher = """
        UNWIND $batch AS record
        
        // Document
        MERGE (d:Document {id: record.workspace_id + '_' + record.company_id + '_' + record.document_id})
        SET d.workspace_id = record.workspace_id,
            d.company_id = record.company_id,
            d.document_id = record.document_id,
            d.source_file = record.source_file
            
        // Evidence
        MERGE (e:Evidence {id: record.workspace_id + '_' + record.company_id + '_' + record.evidence_id})
        SET e.workspace_id = record.workspace_id,
            e.company_id = record.company_id,
            e.evidence_id = record.evidence_id
            
        MERGE (e)-[:FROM_DOCUMENT]->(d)
        
        // Section (Optional)
        FOREACH (sec IN CASE WHEN record.section IS NOT NULL AND record.section <> '' THEN [record.section] ELSE [] END |
            MERGE (s:Section {id: record.workspace_id + '_' + record.company_id + '_' + record.document_id + '_' + sec})
            SET s.workspace_id = record.workspace_id,
                s.company_id = record.company_id,
                s.name = sec
            MERGE (e)-[:IN_SECTION]->(s)
        )
        """
        self.neo4j.execute_query(cypher, {"batch": evidence_list})

    def _build_company_memory(self):
        memory_list = self.db.get_all_company_memory()
        
        cypher = """
        UNWIND $batch AS record
        
        // Company
        MERGE (c:Company {id: record.workspace_id + '_' + record.company_id})
        SET c.workspace_id = record.workspace_id,
            c.company_id = record.company_id
            
        // Metric
        MERGE (m:Metric {id: record.workspace_id + '_' + record.company_id + '_metric_' + record.metric})
        SET m.workspace_id = record.workspace_id,
            m.company_id = record.company_id,
            m.name = record.metric
            
        MERGE (c)-[:HAS_METRIC]->(m)
        
        // Period
        MERGE (p:Period {id: record.workspace_id + '_' + record.company_id + '_period_' + record.period})
        SET p.workspace_id = record.workspace_id,
            p.company_id = record.company_id,
            p.name = record.period
            
        // Financial Fact
        MERGE (f:FinancialFact {id: record.workspace_id + '_' + record.company_id + '_' + record.memory_id})
        SET f.workspace_id = record.workspace_id,
            f.company_id = record.company_id,
            f.value = record.value,
            f.metric = record.metric,
            f.period = record.period
            
        MERGE (c)-[:HAS_FACT]->(f)
        MERGE (f)-[:FOR_METRIC]->(m)
        MERGE (f)-[:FOR_PERIOD]->(p)
        
        // Evidence Links
        WITH record, f
        UNWIND record.source_evidence_ids AS ev_id
        MATCH (e:Evidence {id: record.workspace_id + '_' + record.company_id + '_' + ev_id})
        MERGE (f)-[:SUPPORTED_BY]->(e)
        """
        # Ensure json string arrays are converted back to lists for cypher UNWIND
        import json
        for record in memory_list:
            if isinstance(record['source_evidence_ids'], str):
                try:
                    record['source_evidence_ids'] = json.loads(record['source_evidence_ids'])
                except:
                    record['source_evidence_ids'] = []
            elif record['source_evidence_ids'] is None:
                record['source_evidence_ids'] = []
                
        self.neo4j.execute_query(cypher, {"batch": memory_list})
