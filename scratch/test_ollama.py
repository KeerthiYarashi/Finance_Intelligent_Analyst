from langchain_ollama import ChatOllama
import time

def main():
    print("Testing Ollama with qwen3:8b...")
    
    llm = ChatOllama(model="qwen3:8b", temperature=0)
    
    prompt = "Hello, can you hear me? Respond with a single word: Yes."
    
    start = time.time()
    print("Invoking model...")
    response = llm.invoke(prompt)
    end = time.time()
    
    print(f"Response: {response.content}")
    print(f"Time taken: {end - start:.2f} seconds")

if __name__ == "__main__":
    main()
