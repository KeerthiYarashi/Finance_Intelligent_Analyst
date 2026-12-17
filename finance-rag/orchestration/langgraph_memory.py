"""Session-scoped dialogue using LangGraph's built-in message checkpointer.

Only messages and compact financial context are checkpointed. The financial RAG
execution state (documents, receipts, request locks and usage ledger) stays fresh
for each request. No PostgreSQL conversation reads or writes are performed.
"""
import hashlib
import json
import threading
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph

from orchestration.conversation_memory import ConversationMemory, ConversationState, ConversationTurn


class ConversationThreadState(MessagesState):
    financial_context: dict


class LangGraphConversationMemory:
    memory_backend = 'langgraph_in_memory'

    def __init__(self):
        self.checkpointer = InMemorySaver()
        builder = StateGraph(ConversationThreadState)
        builder.add_node('remember_turn', lambda state: {})
        builder.add_edge(START, 'remember_turn')
        builder.add_edge('remember_turn', END)
        self.graph = builder.compile(checkpointer=self.checkpointer, name='conversation_short_term_memory')
        self._lock = threading.RLock()

    @staticmethod
    def thread_config(conversation_id, workspace_id, company_id):
        scope = json.dumps([workspace_id, company_id, conversation_id], separators=(',', ':'))
        thread_id = hashlib.sha256(scope.encode('utf-8')).hexdigest()
        return {'configurable': {'thread_id': thread_id}}

    def get_state(self, conversation_id, workspace_id, company_id):
        config = self.thread_config(conversation_id, workspace_id, company_id)
        with self._lock:
            values = self.graph.get_state(config).values or {}
        context = values.get('financial_context')
        if context:
            return ConversationState.from_dict(context)
        return ConversationState(conversation_id=conversation_id, workspace_id=workspace_id,
                                 company_id=company_id)

    def resolve(self, conversation_id, workspace_id, company_id, query):
        # Keep the domain-specific resolver; LangGraph owns the stored context.
        resolver = ConversationMemory(db=None)
        resolver._states[conversation_id] = self.get_state(conversation_id, workspace_id, company_id)
        return resolver.resolve(conversation_id, workspace_id, company_id, query)

    def update(self, conversation_id, turn, result):
        workspace = turn.resolution_metadata['workspace_id']
        company = turn.resolution_metadata['company_id']
        config = self.thread_config(conversation_id, workspace, company)
        with self._lock:
            stored = self.graph.get_state(config).values or {}
            if any(message.id == f'{turn.turn_id}:user' for message in stored.get('messages', [])):
                return
            resolver = ConversationMemory(db=None)
            resolver._states[conversation_id] = self.get_state(conversation_id, workspace, company)
            resolver.update(conversation_id, turn, result)
            metadata = {'turn_id': turn.turn_id, 'resolved_query': turn.resolved_query,
                        'resolution_status': turn.resolution_status,
                        'resolution_metadata': turn.resolution_metadata}
            # MessagesState's built-in add_messages reducer appends new messages
            # and replaces an existing message with the same ID on replay.
            self.graph.invoke({'messages': [
                HumanMessage(content=turn.user_query, id=f'{turn.turn_id}:user', additional_kwargs=metadata),
                AIMessage(content=turn.assistant_answer, id=f'{turn.turn_id}:assistant')],
                'financial_context': resolver._states[conversation_id].to_dict()}, config)

    def get_recent_turns(self, conversation_id, limit: Optional[int] = 4, *, workspace_id=None, company_id=None):
        # Never search other scopes to guess a conversation's owner.
        if not conversation_id or workspace_id is None or company_id is None:
            return []
        config = self.thread_config(conversation_id, workspace_id, company_id)
        with self._lock:
            values = self.graph.get_state(config).values or {}
        turns = []
        for message in values.get('messages', []):
            if isinstance(message, HumanMessage):
                data = message.additional_kwargs
                turns.append(ConversationTurn(turn_id=data.get('turn_id', ''),
                    conversation_id=conversation_id, turn_number=len(turns)+1,
                    user_query=str(message.content), resolved_query=data.get('resolved_query', str(message.content)),
                    resolution_status=data.get('resolution_status', ''),
                    resolution_metadata=data.get('resolution_metadata', {})))
            elif isinstance(message, AIMessage) and turns:
                turns[-1].assistant_answer = str(message.content)
        return turns if limit is None else turns[-limit:] if limit > 0 else []

    def format_history_for_prompt(self, conversation_id, limit=None, *, workspace_id=None, company_id=None):
        turns = self.get_recent_turns(conversation_id, limit, workspace_id=workspace_id, company_id=company_id)
        return '\n\n'.join(f'User: {t.user_query}\nAssistant: {t.assistant_answer}' for t in turns)

    def clear(self, conversation_id, workspace_id, company_id):
        config = self.thread_config(conversation_id, workspace_id, company_id)
        with self._lock:
            self.checkpointer.delete_thread(config['configurable']['thread_id'])
