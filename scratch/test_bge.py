from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
import time
import sys

def main():
    print("Testing FastEmbedEmbeddings with BAAI/bge-small-en-v1.5...")
    start_time = time.time()
    
    embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")
    
    sample_text = "This is a test document to check local embeddings."
    print("Generating embedding...")
    vector = embeddings.embed_query(sample_text)
    
    end_time = time.time()
    
    print(f"Embedding successful!")
    print(f"Dimension: {len(vector)}")
    print(f"Time taken: {end_time - start_time:.2f} seconds")
    # fastembed runs on CPU via ONNX by default unless specific providers are configured. 
    # we'll just check if it ran successfully.
    print("Device: Default ONNX Runtime (CPU unless GPU explicitly configured)")

if __name__ == "__main__":
    main()
