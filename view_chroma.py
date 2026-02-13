import sys
import os

# Ensure we can import from local modules
sys.path.append(os.getcwd())

from services.chromadb import ChromaDBService

def view_chroma_content():
    try:
        print("--- Connecting to ChromaDB ---")
        chroma = ChromaDBService()
        collection = chroma.collection

        print(f"Collection Name: {collection.name}")
        count = collection.count()
        print(f"Total Documents: {count}")

        if count == 0:
            print("Collection is empty.")
            return

        print("\n--- Sampling 20 Documents ---")
        results = collection.get(limit=20, include=["metadatas", "documents"])
        


        if not results['ids']:
            print("No documents found.")
            return

        # Header
        print(f"{'ID':<40} | {'Category':<20} | {'SQL_ID':<10} | {'Snippet':<50}")
        print("-" * 130)

        for i, doc_id in enumerate(results['ids']):
            meta = results['metadatas'][i] or {}
            doc = results['documents'][i] or ""
            
            cat = str(meta.get('category', 'N/A'))
            sid = str(meta.get('sql_id') or meta.get('episode_id', 'N/A'))
            
            snippet = doc.replace("\n", " ")  # Flatten snippet
            snippet = (snippet[:47] + "...") if len(snippet) > 47 else snippet
            
            print(f"{doc_id:<40} | {cat:<20} | {sid:<10} | {snippet:<50}")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    view_chroma_content()
