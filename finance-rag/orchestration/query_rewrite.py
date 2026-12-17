class QueryRewriter:
    """
    Abstraction for Query Rewriting.
    Currently acts as a conservative pass-through.
    Will be expanded in later phases to rewrite complex/conversational queries.
    """
    
    def rewrite(self, query: str) -> str:
        # Pass-through for Phase 8
        return query
