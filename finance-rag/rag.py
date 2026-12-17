import os
from typing import List, Dict, Any, TypedDict
from dotenv import load_dotenv
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_ollama import ChatOllama
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.documents import Document
from langgraph.graph import StateGraph, START, END

load_dotenv()

CHROMA_PATH = "chroma_db"

PROMPT_TEMPLATE = """
Answer only from the context provided below. If the context does not contain the answer, reply that the information is not available in the uploaded documents. Do not guess or invent information.

Context:
{context}

Question:
{question}
"""

class GraphState(TypedDict):
    question: str
    top_k: int
    retrieved_documents: List[Document]
    reranked_documents: List[Document]
    answer: str
    citations: List[Dict[str, Any]]

def retrieve_node(state: GraphState):
    embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")
    
    if not os.path.exists(CHROMA_PATH):
        raise FileNotFoundError("ChromaDB not found. Please index documents first.")
        
    db = Chroma(persist_directory=CHROMA_PATH, embedding_function=embeddings)
    base_retriever = db.as_retriever(search_kwargs={"k": 20})
    
    docs = base_retriever.invoke(state["question"])
    return {"retrieved_documents": docs}

def rerank_node(state: GraphState):
    docs = state.get("retrieved_documents", [])
    if not docs:
        return {"reranked_documents": []}
        
    from langchain_community.document_compressors.flashrank_rerank import FlashrankRerank
    compressor = FlashrankRerank(top_n=state["top_k"])
    # Flashrank needs the query and documents
    reranked = compressor.compress_documents(documents=docs, query=state["question"])
    
    return {"reranked_documents": reranked}

def generate_node(state: GraphState):
    docs = state.get("reranked_documents", [])
    if not docs:
        return {
            "answer": "The information is not available in the uploaded documents.",
            "citations": []
        }
        
    context_text = "\n\n---\n\n".join([doc.page_content for doc in docs])
    prompt_template = ChatPromptTemplate.from_template(PROMPT_TEMPLATE)
    prompt = prompt_template.format(context=context_text, question=state["question"])
    
    # Use Ollama model instead of Gemini
    llm = ChatOllama(model="qwen3:8b", temperature=0)
    response = llm.invoke(prompt)
    
    # Extract sources
    sources = []
    for doc in docs:
        source_name = os.path.basename(doc.metadata.get("source", "unknown"))
        page = doc.metadata.get("page", -1)
        sources.append({"file": source_name, "page": page + 1}) # PyPDFLoader pages are 0-indexed
        
    # Deduplicate sources
    unique_sources = []
    seen = set()
    for s in sources:
        key = f"{s['file']}_{s['page']}"
        if key not in seen:
            unique_sources.append(s)
            seen.add(key)
            
    answer_text = response.content
    if isinstance(answer_text, list):
        answer_text = "".join(
            block.get("text", "") if isinstance(block, dict) else str(block) 
            for block in answer_text
        )

    return {
        "answer": answer_text,
        "citations": unique_sources
    }

# Build LangGraph
workflow = StateGraph(GraphState)
workflow.add_node("retrieve", retrieve_node)
workflow.add_node("rerank", rerank_node)
workflow.add_node("generate", generate_node)

workflow.add_edge(START, "retrieve")
workflow.add_edge("retrieve", "rerank")
workflow.add_edge("rerank", "generate")
workflow.add_edge("generate", END)

rag_app = workflow.compile()

def answer_question(question: str, top_k: int = 4) -> dict:
    initial_state = {
        "question": question,
        "top_k": top_k,
        "retrieved_documents": [],
        "reranked_documents": [],
        "answer": "",
        "citations": []
    }
    
    result = rag_app.invoke(initial_state)
    
    return {
        "answer": result["answer"],
        "sources": result["citations"]
    }
