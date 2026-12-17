from langchain_ollama import ChatOllama
import time
import sys

def test_ollama():
    print("Connecting to local Ollama (qwen3:8b) on CPU...")
    try:
        llm = ChatOllama(model="qwen3:8b", temperature=0.7)
        
        prompt = "Hello! Please reply with exactly one sentence proving that you are Qwen running locally on my machine."
        print(f"Sending prompt: '{prompt}'")
        print("\nWaiting for response... (This might take 10-30 seconds on CPU)")
        
        t0 = time.time()
        response = llm.invoke(prompt)
        t1 = time.time()
        
        print("\n" + "="*50)
        print("RESPONSE FROM LOCAL OLLAMA:")
        print("="*50)
        print(response.content)
        print("="*50)
        print(f"Time taken: {t1 - t0:.2f} seconds")
        
    except Exception as e:
        print(f"Failed to connect to Ollama: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    test_ollama()
