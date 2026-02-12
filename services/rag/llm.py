# from openai import OpenAI
# from langchain_openai import ChatOpenAI
# from langchain.schema import HumanMessage
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv
import os
from langchain_groq import ChatGroq

load_dotenv()

# from angchain_groq import ChatGroq

llm = ChatGroq(model="llama-3.1-8b-instant", groq_api_key=os.getenv("GROQ_API_KEY"), temperature=0.2, streaming=True)


# client = OpenAI()

def generate_answer(context: str, query: str):
    prompt = f"""
You are a RAG assistant. Use the context given.
If context doesn't answer, say "Not found in knowledge base".

CONTEXT:
{context}

USER QUESTION:
{query}

ANSWER:
"""
    return llm.invoke([HumanMessage(content=prompt)])
