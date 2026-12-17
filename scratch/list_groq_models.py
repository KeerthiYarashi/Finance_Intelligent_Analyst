import os
from groq import Groq
from dotenv import load_dotenv

def list_models():
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("GROQ_API_KEY not found in .env")
        return

    print("Querying Groq API for available models...")
    try:
        client = Groq(api_key=api_key)
        models = client.models.list()
        print("\nAvailable Models:")
        for model in models.data:
            print(f"- {model.id}")
    except Exception as e:
        print(f"Failed to fetch models: {e}")

if __name__ == "__main__":
    list_models()
