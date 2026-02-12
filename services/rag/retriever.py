from services.chromadb import ChromaDBService

def retrieve_context(query: str, n_results: int = 5, sql_id: str | None = None):
    print("Retrieving context for query:", query, "with sql_id:", sql_id, "and n_results:", n_results)
    chroma = ChromaDBService()
    
    where_filter = {"sql_id": sql_id} if sql_id is not None else None
    print("Using where_filter:", where_filter)
    results = chroma.query(text=query, 
                           n_results=n_results,
                           where=where_filter)

    if not results:
        return "No matching document found", []
    
     # Sort by highest similarity score
    results_sorted = sorted(results, key=lambda x: x.get("metadata", {}).get("similarity", 0), reverse=True)
    context = "\n\n---\n".join([r["text"] for r in results_sorted])

    return context, [results_sorted[0]]
