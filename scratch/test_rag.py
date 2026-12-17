import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'finance-rag'))

try:
    from rag import rag_app, answer_question
    print("LangGraph compiled successfully!")
except Exception as e:
    print(f"Error compiling LangGraph: {e}")
