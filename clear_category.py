import sys
import os

# Ensure we can import from local modules
sys.path.append(os.getcwd())

from services.chromadb import ChromaDBService

def clear_ai_ml_category():
    target_category = "AI/ML"
    print(f"--- Clearing ChromaDB data for category: '{target_category}' ---")
    
    try:
        chroma = ChromaDBService()
        collection = chroma.collection
        
        # Verify first
        results = collection.get(where={"category": target_category})
        count = len(results['ids'])
        
        if count == 0:
            print(f"No documents found for category '{target_category}'. Nothing to delete.")
            return

        print(f"Found {count} documents. Deleting...")
        
        collection.delete(where={"category": target_category})
        
        print(f"✅ Successfully deleted {count} documents from category '{target_category}'.")
        
        # Verify after deletion
        results_after = collection.get(where={"category": target_category})
        print(f"Remaining documents in '{target_category}': {len(results_after['ids'])}")

    except Exception as e:
        print(f"Error executing deletion: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    clear_ai_ml_category()
