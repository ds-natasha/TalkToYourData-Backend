import chromadb
from chromadb.utils import embedding_functions
# from openai import OpenAI
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer


load_dotenv()

embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
# client = OpenAI(api_key=OPENAI_API_KEY)

class ChromaDBService:
    def __init__(self):
        self.chroma_client = chromadb.PersistentClient(path="./database/chromadb")
        self.collection = self.chroma_client.get_or_create_collection(
            name="ai_tutor_docs_v2"
        )
    
    def embed(self, text: str):
        return embedding_model.encode(text).tolist()
    
    def query(self, text, n_results=5, where: dict | None = None):
        # embedding = client.embeddings.create(
        #     model="text-embedding-3-large",
        #     input=text
        # ).data[0].embedding
        embedding = self.embed(text)

        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            include=["documents", "metadatas","distances"]
            ,where=where
        )

        return [
            {"text": doc, "metadata": meta}
            for doc, meta in zip(results["documents"][0], results["metadatas"][0])
        ]
    
    def query_by_embedding(self, embedding, n_results=8):
        return self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            include=["metadatas", "distances"]
        )


    def add(self, doc_id, text, metadata):
        # embedding = client.embeddings.create(
        #     model="text-embedding-3-large",
        #     input=text
        # ).data[0].embedding
        embedding = self.embed(text)

        self.collection.add(
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata],
            ids=[doc_id]
        )

    def get_all(self):
        results = self.collection.get(include=["documents", "metadatas", "embeddings"])
        
        output = []
        for i in range(len(results["ids"])):
            output.append({
                "id": results["ids"][i],
                "text": results["documents"][i],
                "metadata": results["metadatas"][i]
            })

        return output