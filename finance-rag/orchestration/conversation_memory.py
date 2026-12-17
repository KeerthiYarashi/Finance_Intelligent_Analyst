import re
import uuid
import json
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
from datetime import datetime

logger = logging.getLogger(__name__)


# --- Data Classes ---

@dataclass
class ConversationState:
    """Structured conversational state for the current conversation."""
    conversation_id: str = ""
    workspace_id: str = ""
    company_id: str = ""

    active_company: str = ""
    active_metrics: List[str] = field(default_factory=list)
    active_periods: List[str] = field(default_factory=list)
    active_dimensions: List[str] = field(default_factory=list)
    active_entities: List[str] = field(default_factory=list)

    current_intent: str = ""
    previous_intent: str = ""

    current_query: str = ""
    resolved_query: str = ""

    last_source_evidence_ids: List[str] = field(default_factory=list)
    last_calculation: Optional[Dict[str, Any]] = None

    turn_number: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "ConversationState":
        s = ConversationState()
        for k, v in d.items():
            if hasattr(s, k):
                setattr(s, k, v)
        return s


@dataclass
class ConversationResolution:
    """Result of resolving a raw query against conversational state."""
    raw_query: str = ""
    resolved_query: str = ""
    status: str = "RESOLVED"  # RESOLVED | PARTIALLY_RESOLVED | AMBIGUOUS | INSUFFICIENT_CONTEXT
    confidence: float = 1.0
    inherited_fields: Dict[str, Any] = field(default_factory=dict)
    replaced_fields: Dict[str, Any] = field(default_factory=dict)
    references: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConversationTurn:
    """A single turn in the conversation."""
    turn_id: str = ""
    conversation_id: str = ""
    turn_number: int = 0
    user_query: str = ""
    resolved_query: str = ""
    resolution_status: str = ""
    resolution_metadata: Dict[str, Any] = field(default_factory=dict)
    assistant_answer: str = ""
    source_evidence_ids: List[str] = field(default_factory=list)
    calculation: Optional[Dict[str, Any]] = None


# --- Patterns for deterministic resolution ---

# Period patterns: FY25, FY2025, Q1 FY25, H1 2025, 2025, etc.
_PERIOD_RE = re.compile(
    r'\b(FY\s*\d{2,4}\s*Q[1-4]|(?:Q[1-4])\s*(?:FY)?\s*\d{2,4}|FY\s*\d{2,4}|(?:H[12])\s*\d{2,4}|20\d{2})\b',
    re.IGNORECASE
)

# Relative period references
_RELATIVE_PERIOD_RE = re.compile(
    r'\b(previous\s+year|next\s+year|prior\s+year|following\s+year|last\s+year|year\s+before)\b',
    re.IGNORECASE
)

# Follow-up cues
_FOLLOWUP_CUES = re.compile(
    r'^(what\s+about|and\s+|how\s+about|and\s+what\s+about|what\s+was\s+it\s+in)\b',
    re.IGNORECASE
)

# Comparison cues
_COMPARISON_CUES = re.compile(
    r'\b(compare|compared|comparing|comparison|comapre|compair|versus|vs|show\s+the\s+difference|what\s+is\s+the\s+difference)\b',
    re.IGNORECASE
)

# Growth / calculation cues
_GROWTH_CUES = re.compile(
    r'\b(how\s+much\s+did\s+it\s+grow|how\s+much\s+did\s+it\s+change|what\s+was\s+the\s+growth|what\s+was\s+the\s+change|percentage\s+change|growth\s+rate|did\s+it\s+grow|did\s+it\s+change)\b',
    re.IGNORECASE
)

# Pronoun / coreference cues
_PRONOUN_CUES = re.compile(
    r'\b(it|that|this|they|the\s+company|the\s+segment|the\s+metric|that\s+number)\b',
    re.IGNORECASE
)

# Common financial metrics
_METRIC_KEYWORDS = [
    'revenue', 'profit', 'income', 'loss', 'earnings', 'ebitda', 'ebit',
    'margin', 'expenses', 'cost', 'operating income', 'net income',
    'gross profit', 'gross margin', 'operating margin', 'net margin',
    'free cash flow', 'cash flow', 'capex', 'depreciation', 'amortization',
    'eps', 'dividend', 'assets', 'liabilities', 'equity', 'debt',
    'sales', 'roe', 'roa', 'roi'
]

# Common company names (partial, for heuristic extraction)
_COMPANY_NAMES = [
    'microsoft', 'apple', 'google', 'alphabet', 'amazon', 'meta', 'facebook',
    'tesla', 'nvidia', 'amd', 'intel', 'ibm', 'oracle', 'salesforce',
    'netflix', 'disney', 'walmart', 'jpmorgan', 'goldman sachs',
    'bank of america', 'wells fargo', 'citigroup', 'morgan stanley'
]

# Segment / dimension keywords
_DIMENSION_KEYWORDS = [
    'azure', 'aws', 'gcp', 'cloud', 'intelligent cloud',
    'productivity and business processes', 'more personal computing',
    'devices', 'gaming', 'search', 'linkedin', 'office', 'windows',
    'advertising', 'services', 'hardware', 'software', 'subscription'
]


class ConversationMemory:
    """
    Phase 18 — Short-Term Conversation Memory.

    Maintains structured conversational state and resolves ambiguous follow-up
    queries into fully qualified query representations before they reach
    Semantic Cache or Retrieval.
    """

    def __init__(self, db=None):
        self.db = db
        self._states: Dict[str, ConversationState] = {}  # in-memory fallback
        self._turns: Dict[str, List[ConversationTurn]] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def resolve(
        self,
        conversation_id: str,
        workspace_id: str,
        company_id: str,
        query: str,
    ) -> ConversationResolution:
        """
        Resolve a raw user query against the current conversation state.
        Returns a ConversationResolution with the fully-qualified query.
        """
        state = self.get_state(conversation_id, workspace_id, company_id)

        # First turn or standalone query?
        if state.turn_number == 0:
            return self._resolve_first_turn(query, state)

        return self._resolve_followup(query, state)

    def update(
        self,
        conversation_id: str,
        turn: ConversationTurn,
        result: Dict[str, Any],
    ) -> None:
        """
        Update conversational state after a completed turn.
        """
        state = self._states.get(conversation_id)
        if state is None:
            state = ConversationState(
                conversation_id=conversation_id,
                workspace_id=turn.resolution_metadata.get("workspace_id", ""),
                company_id=turn.resolution_metadata.get("company_id", ""),
            )

        resolved = turn.resolved_query or turn.user_query

        # Extract structured state from the resolved query
        company = self._extract_company(resolved)
        metrics = self._extract_metrics(resolved)
        periods = self._extract_periods(resolved)
        dimensions = self._extract_dimensions(resolved)
        intent = self._classify_intent(resolved)

        # Update state
        if company:
            state.active_company = company
        if metrics:
            state.active_metrics = metrics
        if periods:
            # Accumulate periods for comparison support
            existing = set(state.active_periods)
            for p in periods:
                existing.add(p)
            state.active_periods = sorted(existing)
        if dimensions:
            state.active_dimensions = dimensions

        state.previous_intent = state.current_intent
        state.current_intent = intent
        state.current_query = turn.user_query
        state.resolved_query = resolved
        state.turn_number += 1

        # Store evidence references (not values)
        evidence_ids = []
        for src in result.get("sources", []):
            evidence_ids.extend(src.get("evidence_ids", []))
        state.last_source_evidence_ids = evidence_ids

        if result.get("calculation"):
            state.last_calculation = result["calculation"]

        self._states[conversation_id] = state
        if conversation_id not in self._turns:
            self._turns[conversation_id] = []
        self._turns[conversation_id].append(turn)

        # Persist turn to DB if available
        if self.db:
            self._persist_turn(turn)
            self._persist_state(state)

    def get_recent_turns(self, conversation_id: str, limit: Optional[int] = 4) -> List[ConversationTurn]:
        """Retrieve turns in order; limit=None returns the complete conversation."""
        if not conversation_id:
            return []
        turns = self._turns.get(conversation_id, [])
        if not turns and self.db:
            try:
                sql = """
                SELECT turn_id, conversation_id, turn_number, user_query, resolved_query,
                       assistant_answer, source_evidence_ids, calculation
                FROM conversation_turns
                WHERE conversation_id = %s
                ORDER BY turn_number ASC;
                """
                with self.db.get_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute(sql, (conversation_id,))
                        rows = cur.fetchall()
                        loaded_turns = []
                        for r in rows:
                            loaded_turns.append(ConversationTurn(
                                turn_id=r["turn_id"],
                                conversation_id=r["conversation_id"],
                                turn_number=r["turn_number"],
                                user_query=r["user_query"],
                                resolved_query=r["resolved_query"],
                                assistant_answer=r.get("assistant_answer") or "",
                            ))
                        self._turns[conversation_id] = loaded_turns
                        turns = loaded_turns
            except Exception as e:
                logger.error(f"Failed to load turns: {e}")
        if limit is None:
            return list(turns)
        return turns[-limit:] if limit > 0 else []

    def format_history_for_prompt(self, conversation_id: str, limit: Optional[int] = None, *, workspace_id=None, company_id=None) -> str:
        """Format all prior turns by default, preserving complete answer text."""
        turns = self.get_recent_turns(conversation_id, limit=limit)
        if not turns:
            return ""
        lines = []
        for t in turns:
            q = (t.user_query or "").strip()
            a = (t.assistant_answer or "").strip()
            if not q:
                continue
            lines.append(f"User: {q}\nAssistant: {a}")
        return "\n\n".join(lines)

    def get_state(
        self,
        conversation_id: str,
        workspace_id: str,
        company_id: str,
    ) -> ConversationState:
        """
        Retrieve the current conversation state.
        """
        state = self._states.get(conversation_id)
        if state is None:
            # Try loading from DB
            if self.db:
                state = self._load_state(conversation_id, workspace_id, company_id)
            if state is None:
                state = ConversationState(
                    conversation_id=conversation_id,
                    workspace_id=workspace_id,
                    company_id=company_id,
                )
                self._states[conversation_id] = state
        # Enforce isolation: state must match workspace/company
        if state.workspace_id != workspace_id or state.company_id != company_id:
            state = ConversationState(
                conversation_id=conversation_id,
                workspace_id=workspace_id,
                company_id=company_id,
            )
            self._states[conversation_id] = state
        return state

    # ------------------------------------------------------------------
    # Resolution Logic
    # ------------------------------------------------------------------

    def _resolve_first_turn(self, query: str, state: ConversationState) -> ConversationResolution:
        """First turn: check if query is self-contained."""
        company = self._extract_company(query)
        metrics = self._extract_metrics(query)
        periods = self._extract_periods(query)

        # Check if the query is a bare follow-up without any context
        if self._is_followup_fragment(query) and not company and not metrics:
            return ConversationResolution(
                raw_query=query,
                resolved_query=query,
                status="INSUFFICIENT_CONTEXT",
                confidence=0.2,
                inherited_fields={},
                replaced_fields={},
            )

        # Self-contained query
        return ConversationResolution(
            raw_query=query,
            resolved_query=query,
            status="RESOLVED",
            confidence=1.0,
            inherited_fields={},
            replaced_fields={},
        )

    def _resolve_followup(self, query: str, state: ConversationState) -> ConversationResolution:
        """Resolve a follow-up query using conversational state."""
        inherited = {}
        replaced = {}

        # Extract what the current query explicitly provides
        current_company = self._extract_company(query)
        current_metrics = self._extract_metrics(query)
        current_periods = self._extract_periods(query)
        current_dimensions = self._extract_dimensions(query)
        current_intent = self._classify_intent(query)

        # "What about Q4?" replaces the quarter, inheriting only the year.
        # A bare quarter is not a complete fiscal period and must never fall
        # back to the previous quarter or the corpus's default year.
        bare_quarters = re.findall(r'\bQ([1-4])\b', query, re.I)
        if bare_quarters and not current_periods:
            from orchestration.fiscal_periods import extract_fiscal_periods
            recent = extract_fiscal_periods(state.resolved_query)
            years = {p[:4] for p in recent}
            if not years:
                years = {p[:4] for text in state.active_periods for p in extract_fiscal_periods(text)}
            if len(years) != 1:
                return ConversationResolution(raw_query=query, resolved_query=query,
                    status='AMBIGUOUS', confidence=0.3,
                    references={'missing': 'fiscal_year', 'quarters': bare_quarters})
            fiscal_year = next(iter(years))
            current_periods = list(dict.fromkeys(f'{fiscal_year} Q{q}' for q in bare_quarters))
            inherited['fiscal_year'] = fiscal_year

        # A complete new question overrides history, including comparison/growth
        # requests. Never replace its quarters or discard its additional metrics.
        if current_company and current_metrics and current_periods:
            return ConversationResolution(
                raw_query=query, resolved_query=query, status='RESOLVED', confidence=1.0,
                inherited_fields={}, replaced_fields={'periods': {'from': state.active_periods, 'to': current_periods}}
                if current_periods != state.active_periods else {},
            )

        # Check for comparison requests
        if _COMPARISON_CUES.search(query):
            return self._resolve_comparison(query, state)

        # Check for growth/calculation requests
        if _GROWTH_CUES.search(query):
            return self._resolve_growth(query, state)

        # Determine what needs to be inherited
        company = current_company or state.active_company
        metrics = current_metrics or state.active_metrics
        periods = current_periods or state.active_periods
        dimensions = current_dimensions or state.active_dimensions

        if not current_company and state.active_company:
            inherited["company"] = state.active_company
        if not current_metrics and state.active_metrics:
            inherited["metrics"] = state.active_metrics
        if current_periods and state.active_periods and current_periods != state.active_periods:
            replaced["periods"] = {"from": state.active_periods, "to": current_periods}

        # If this looks like a follow-up but we have no state to inherit
        if self._is_followup_fragment(query) and not company and not metrics:
            return ConversationResolution(
                raw_query=query,
                resolved_query=query,
                status="INSUFFICIENT_CONTEXT",
                confidence=0.2,
                inherited_fields=inherited,
                replaced_fields=replaced,
            )

        # Check for pronoun ambiguity
        if _PRONOUN_CUES.search(query) and not current_metrics:
            if len(state.active_metrics) > 1 and not current_dimensions:
                return ConversationResolution(
                    raw_query=query,
                    resolved_query=query,
                    status="AMBIGUOUS",
                    confidence=0.4,
                    inherited_fields=inherited,
                    replaced_fields=replaced,
                )

        # Build the resolved query
        resolved = self._build_resolved_query(
            query=query,
            company=company,
            metrics=metrics,
            periods=periods,
            dimensions=dimensions,
            intent=current_intent,
            state=state,
        )

        # Determine confidence
        confidence = 1.0
        if inherited:
            confidence = 0.9
        if not company:
            confidence = min(confidence, 0.5)

        status = "RESOLVED" if confidence >= 0.7 else "PARTIALLY_RESOLVED"

        return ConversationResolution(
            raw_query=query,
            resolved_query=resolved,
            status=status,
            confidence=confidence,
            inherited_fields=inherited,
            replaced_fields=replaced,
        )

    def _resolve_comparison(self, query: str, state: ConversationState) -> ConversationResolution:
        """Resolve a comparison request using accumulated state."""
        inherited = {}

        company = self._extract_company(query) or state.active_company or self._extract_company(state.company_id)
        metrics = self._extract_metrics(query) or state.active_metrics
        
        # Combine explicit query periods with accumulated state periods
        explicit_periods = self._extract_periods(query)
        all_periods = set(explicit_periods if len(explicit_periods) >= 2 else state.active_periods + explicit_periods)
        periods = sorted(list(all_periods))

        if not company:
            return ConversationResolution(
                raw_query=query, resolved_query=query,
                status="INSUFFICIENT_CONTEXT", confidence=0.2,
            )

        if len(periods) < 2:
            return ConversationResolution(
                raw_query=query, resolved_query=query,
                status="INSUFFICIENT_CONTEXT", confidence=0.3,
                inherited_fields={"company": company},
            )

        metric_str = ' and '.join(metrics) if metrics else "performance"
        resolved = f"Compare {company}'s {metric_str} between {periods[0]} and {periods[-1]}."

        inherited["company"] = company
        inherited["metrics"] = metrics
        inherited["periods"] = periods

        return ConversationResolution(
            raw_query=query,
            resolved_query=resolved,
            status="RESOLVED",
            confidence=0.85,
            inherited_fields=inherited,
            replaced_fields={},
        )

    def _resolve_growth(self, query: str, state: ConversationState) -> ConversationResolution:
        """Resolve a growth/change calculation request."""
        inherited = {}

        company = self._extract_company(query) or state.active_company
        metrics = self._extract_metrics(query) or state.active_metrics
        periods = self._extract_periods(query)

        if not periods:
            periods = state.active_periods

        # Ambiguity check: multiple metrics and pronoun reference
        if not self._extract_metrics(query) and len(state.active_metrics) > 1:
            return ConversationResolution(
                raw_query=query, resolved_query=query,
                status="AMBIGUOUS", confidence=0.4,
                inherited_fields={"company": company, "metrics": state.active_metrics},
            )

        if not company or not metrics:
            return ConversationResolution(
                raw_query=query, resolved_query=query,
                status="INSUFFICIENT_CONTEXT", confidence=0.3,
            )

        if len(periods) < 2:
            # Combine current query periods with state periods
            all_periods = set(state.active_periods + periods)
            periods = sorted(list(all_periods))
            
            if len(periods) < 2:
                return ConversationResolution(
                    raw_query=query, resolved_query=query,
                    status="PARTIALLY_RESOLVED", confidence=0.5,
                    inherited_fields={"company": company, "metrics": metrics},
                )

        metric_str = metrics[0] if metrics else "performance"
        resolved = f"Calculate the percentage growth in {company}'s {metric_str} from {periods[0]} to {periods[-1]}."

        inherited["company"] = company
        inherited["metrics"] = metrics
        inherited["periods"] = periods

        return ConversationResolution(
            raw_query=query,
            resolved_query=resolved,
            status="RESOLVED",
            confidence=0.85,
            inherited_fields=inherited,
            replaced_fields={},
        )

    # ------------------------------------------------------------------
    # Query Construction
    # ------------------------------------------------------------------

    def _build_resolved_query(
        self,
        query: str,
        company: str,
        metrics: List[str],
        periods: List[str],
        dimensions: List[str],
        intent: str,
        state: ConversationState,
    ) -> str:
        """Build a fully qualified query from components."""

        # If the query already contains company, metrics, and period, it's likely self-contained
        has_company = bool(self._extract_company(query))
        has_metrics = bool(self._extract_metrics(query))
        has_periods = bool(self._extract_periods(query))

        if has_company and has_metrics and has_periods:
            return query  # Already fully qualified

        # If this is a short follow-up fragment, construct from state
        if self._is_followup_fragment(query):
            metric_str = metrics[0] if metrics else ""
            period_str = ""

            # Extract the explicit period from the fragment
            explicit_periods = self._extract_periods(query)
            if explicit_periods:
                period_str = explicit_periods[0]
            elif periods:
                period_str = ' and '.join(periods)

            dim_str = ""
            explicit_dims = self._extract_dimensions(query)
            if explicit_dims:
                dim_str = f"'s {explicit_dims[0]}"
            elif dimensions:
                dim_str = f"'s {dimensions[0]}" if self._extract_dimensions(query) else ""

            if company and metric_str and period_str:
                return f"What was {company}{dim_str}'s {metric_str} in {period_str}?"
            elif company and metric_str:
                return f"What was {company}{dim_str}'s {metric_str}?"

        # For non-fragment queries that just need enrichment, return as-is
        # The state is tracked but the query may be sufficiently clear
        return query

    # ------------------------------------------------------------------
    # Extraction Helpers
    # ------------------------------------------------------------------

    def _extract_company(self, text: str) -> str:
        text_lower = text.lower()
        for name in _COMPANY_NAMES:
            if name in text_lower:
                return name.title()
        return ""

    def _extract_metrics(self, text: str) -> List[str]:
        text_lower = text.lower()
        found = []
        for kw in _METRIC_KEYWORDS:
            if kw in text_lower:
                found.append(kw)
        return found

    def _extract_periods(self, text: str) -> List[str]:
        from orchestration.fiscal_periods import extract_fiscal_periods
        canonical = extract_fiscal_periods(text)
        return sorted(re.sub(r'^(FY\d{2})(Q[1-4])$', r'\1 \2', p) for p in canonical) if canonical else _PERIOD_RE.findall(text)

    def _extract_dimensions(self, text: str) -> List[str]:
        text_lower = text.lower()
        found = []
        for kw in _DIMENSION_KEYWORDS:
            if kw in text_lower:
                found.append(kw)
        return found

    def _classify_intent(self, query: str) -> str:
        query_lower = query.lower()
        if _COMPARISON_CUES.search(query):
            return "COMPARISON"
        if _GROWTH_CUES.search(query):
            return "CALCULATION"
        if any(kw in query_lower for kw in ['trend', 'over time', 'trajectory']):
            return "TREND"
        numerical_kw = ['revenue', 'profit', 'margin', 'growth', 'calculate', '%', 'percent']
        if any(kw in query_lower for kw in numerical_kw):
            return "NUMERICAL"
        return "FACTUAL"

    def _is_followup_fragment(self, query: str) -> bool:
        """Check if a query looks like a conversational follow-up fragment."""
        if _FOLLOWUP_CUES.search(query):
            return True
        # Very short queries with only a period reference
        if len(query.split()) <= 4 and self._extract_periods(query):
            return True
        return False

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _persist_turn(self, turn: ConversationTurn):
        if not self.db:
            return
        try:
            # Ensure conversation exists
            self._ensure_conversation(turn.conversation_id,
                                      turn.resolution_metadata.get("workspace_id", ""),
                                      turn.resolution_metadata.get("company_id", ""))

            sql = """
            INSERT INTO conversation_turns (
                turn_id, conversation_id, turn_number, user_query, resolved_query,
                resolution_status, resolution_metadata, assistant_answer,
                source_evidence_ids, calculation
            ) VALUES (
                %(turn_id)s, %(conversation_id)s, %(turn_number)s, %(user_query)s,
                %(resolved_query)s, %(resolution_status)s, %(resolution_metadata)s,
                %(assistant_answer)s, %(source_evidence_ids)s, %(calculation)s
            ) ON CONFLICT (turn_id) DO NOTHING;
            """
            params = {
                "turn_id": turn.turn_id,
                "conversation_id": turn.conversation_id,
                "turn_number": turn.turn_number,
                "user_query": turn.user_query,
                "resolved_query": turn.resolved_query,
                "resolution_status": turn.resolution_status,
                "resolution_metadata": json.dumps(turn.resolution_metadata),
                "assistant_answer": turn.assistant_answer,
                "source_evidence_ids": json.dumps(turn.source_evidence_ids),
                "calculation": json.dumps(turn.calculation) if turn.calculation else None,
            }
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, params)
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to persist turn: {e}")

    def _persist_state(self, state: ConversationState):
        if not self.db:
            return
        try:
            sql = """
            UPDATE conversations SET state = %s, updated_at = CURRENT_TIMESTAMP
            WHERE conversation_id = %s;
            """
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (json.dumps(state.to_dict()), state.conversation_id))
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to persist state: {e}")

    def _ensure_conversation(self, conversation_id: str, workspace_id: str, company_id: str):
        if not self.db:
            return
        sql = """
        INSERT INTO conversations (conversation_id, workspace_id, company_id)
        VALUES (%s, %s, %s)
        ON CONFLICT (conversation_id) DO NOTHING;
        """
        with self.db.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (conversation_id, workspace_id, company_id))
            conn.commit()

    def _load_state(self, conversation_id: str, workspace_id: str, company_id: str) -> Optional[ConversationState]:
        if not self.db:
            return None
        try:
            sql = """
            SELECT state FROM conversations
            WHERE conversation_id = %s AND workspace_id = %s AND company_id = %s;
            """
            with self.db.get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, (conversation_id, workspace_id, company_id))
                    row = cur.fetchone()
                    if row and row.get("state"):
                        state_data = row["state"]
                        if isinstance(state_data, str):
                            state_data = json.loads(state_data)
                        s = ConversationState.from_dict(state_data)
                        self._states[conversation_id] = s
                        return s
        except Exception as e:
            logger.error(f"Failed to load state: {e}")
        return None
