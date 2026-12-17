# Built-in LangGraph short-term memory

The production orchestrator now uses `LangGraphConversationMemory`, backed by
LangGraph's `MessagesState` (including its `add_messages` reducer) and
`InMemorySaver`. It compiles a dedicated conversation graph with the built-in
checkpointer and invokes it with `configurable.thread_id`.

The thread ID hashes the workspace, company and conversation ID together.
Only that thread's user/assistant messages and compact financial context are
checkpointed. The request-local RAG graph keeps financial documents, usage locks,
recovery counters and intermediate answers out of conversation checkpoints.
This prevents stale results from leaking into a later request.

`load_memory` resolves the current question using the checkpointed financial
context and formats the checkpointed dialogue for the generation prompt. The
domain-specific Python fiscal-period resolver remains in use; storage of its
context belongs to LangGraph. `persist_memory` appends the final user/assistant
turn through the built-in message reducer.

New active-chat turns do not read or write PostgreSQL conversation tables.
Existing database conversation records are retained. Uploaded document storage
and verified company-fact storage are separate from this session memory.

Memory lives in the backend process and is lost on restart. A new conversation
ID starts a separate thread. `clear(conversation_id, workspace_id, company_id)`
deletes a thread's in-memory checkpoints. Closing a browser alone does not
signal the server to delete its thread. Multiple backend workers each have their
own RAM; this configuration is intended for the current single-worker setup.

Source: https://docs.langchain.com/oss/python/langgraph/add-memory
