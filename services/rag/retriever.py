from services.chromadb import ChromaDBService

def retrieve_context(query: str, n_results: int = 5, sql_id: str | None = None, category: str | None = None):
    print("Retrieving context for query:", query, "with sql_id:", sql_id, "category:", category, "and n_results:", n_results)
    chroma = ChromaDBService()
    
    where_conditions = []
    if sql_id:
        # Note: Some embeddings might use 'episode_id' instead of 'sql_id'. 
        # For now, we respect the incoming argument, but be aware of schema mismatch in embed.py.
        # Ideally, we should check both or standardize. 
        # Given existing code uses 'sql_id', we keep it, but maybe we should use 'episode_id' if that's what's in DB?
        # Let's stick to what was there for sql_id to strictly follow instructions, 
        # but if we want to support the new Category feature which comes from get_metadata_details,
        # we know get_metadata_details uses 'episode_id'.
        # However, to avoid breaking existing 'sql_id' calls, we'll just add category logic.
        where_conditions.append({"sql_id": sql_id})
    
    if category:
        where_conditions.append({"category": category})
        
    if len(where_conditions) > 1:
        where_filter = {"$and": where_conditions}
    elif len(where_conditions) == 1:
        where_filter = where_conditions[0]
    else:
        where_filter = None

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
