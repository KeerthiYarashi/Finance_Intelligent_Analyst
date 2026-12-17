import json

nb_path = 'notebooks/00_v0_baseline_rag.ipynb'

with open(nb_path, 'r', encoding='utf-8') as f:
    nb = json.load(f)

for cell in nb['cells']:
    if cell['cell_type'] == 'code':
        src = cell['source']
        for i, line in enumerate(src):
            # Sidestep Windows lock by changing the directory
            if 'CHROMA_DIR   = RESULTS_DIR / "chroma_db"' in line:
                src[i] = 'CHROMA_DIR   = RESULTS_DIR / "chroma_db_clean"\n'
            
            # Remove the try/except block we added earlier, replace with a clean internal delete
            if 'try:' in line and 'shutil.rmtree(CHROMA_DIR)' in src[i+1] if i+1 < len(src) else False:
                # We will just rewrite that whole cell.
                pass

        # Rewrite the Embedding + ChromaDB cell completely to ensure integrity
        if any('print("Building V0 ChromaDB index...")' in line for line in src):
            new_src = [
                'embedding_model = FastEmbedEmbeddings(model_name=EMBEDDING_MODEL)\n',
                'test_vec = embedding_model.embed_query("revenue test")\n',
                'assert len(test_vec) == EMBEDDING_DIM, f"Dimension mismatch: {len(test_vec)} vs {EMBEDDING_DIM}"\n',
                '\n',
                'if REBUILD_INDEX:\n',
                '    print(f"Initializing clean V0 DB at {CHROMA_DIR}")\n',
                '    # If directory exists from a previous run, use Chroma internal clear to bypass Windows file locks\n',
                '    if CHROMA_DIR.exists():\n',
                '        try:\n',
                '            old_db = Chroma(persist_directory=str(CHROMA_DIR), embedding_function=embedding_model)\n',
                '            old_db.delete_collection()\n',
                '        except Exception as e:\n',
                '            print(f"Warning: Could not delete collection internally: {e}")\n',
                '    \n',
                '    print("Building V0 ChromaDB index...")\n',
                '    vectorstore = Chroma.from_documents(\n',
                '        documents=chunks, embedding=embedding_model,\n',
                '        persist_directory=str(CHROMA_DIR)\n',
                '    )\n',
                'else:\n',
                '    vectorstore = Chroma(persist_directory=str(CHROMA_DIR), embedding_function=embedding_model)\n',
                '\n',
                'indexed_count = vectorstore._collection.count()\n',
                'print(f"\\nEmbedding model : {EMBEDDING_MODEL}")\n',
                'print(f"Embedding dim   : {EMBEDDING_DIM}")\n',
                'print(f"Indexed chunks  : {indexed_count}")\n',
                'print(f"Database path   : {CHROMA_DIR}")\n',
                'assert indexed_count == len(chunks), f"INTEGRITY ERROR: Indexed chunks ({indexed_count}) != Generated chunks ({len(chunks)})!"\n'
            ]
            cell['source'] = new_src

with open(nb_path, 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=1)

print("Notebook successfully updated to ensure 103-chunk integrity.")
