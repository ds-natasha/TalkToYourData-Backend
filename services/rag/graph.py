from langgraph.graph import StateGraph, END, MessagesState
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from services.rag.retriever import retrieve_context
from services.rag.llm import llm
from prompts.rag_prompt import template
from typing import TypedDict, Optional

class RAGMessagesState(MessagesState):
    upload_id: Optional[str]
    category: Optional[str]
    context: Optional[str]

def build_rag_graph():
    graph = StateGraph(RAGMessagesState)

    # 🔹 1. Retrieve context (NO message mutation)
    def retrieval_node(state: RAGMessagesState):
        user_query = state["messages"][-1].content
        upload_id = state.get("upload_id")
        category = state.get("category")
        
        print(f"DEBUG: Retrieval Node - query: {user_query}, upload_id: {upload_id}, category: {category}")

        context, _ = retrieve_context(
            user_query,
            sql_id=upload_id,
            category=category,
        )

        return { "query": user_query, 
                "sql_id": upload_id,
                "category": category,
                "context": context}

    # 🔹 2. LLM node (APPENDS AI message)
    def llm_node(state: RAGMessagesState):
        context = state.get("context", "")
        user_query = state["messages"][-1].content

        messages = (
            [SystemMessage(content=template)]
            + state["messages"]      
            + [
                HumanMessage(
                    content=f"""{context}

                    {user_query}"""
            ),
        ])

        response = llm.invoke(messages)

        return {
            "messages": [AIMessage(content=response.content)]
        }

    graph.add_node("retriever", retrieval_node)
    graph.add_node("llm", llm_node)

    graph.set_entry_point("retriever")
    graph.add_edge("retriever", "llm")
    graph.add_edge("llm", END)

    checkpointer = MemorySaver()

    return graph.compile(checkpointer=checkpointer)


# from langgraph.graph import StateGraph, END
# from .retriever import retrieve_context
# from .llm import llm
# from typing import TypedDict
# from langchain_core.runnables import RunnableLambda
# from langchain_core.messages import SystemMessage, HumanMessage
# from prompts.rag_prompt import template
# from langgraph.graph import StateGraph, MessagesState
# from langgraph.checkpoint.memory import MemorySaver

# class RAGState(TypedDict):
#     query: str
#     sql_id: str | None
#     context: str
#     route: str
#     # answer: str
#     # n_results: int
    
# def build_rag_graph():



#     def retrieval_node(state):
#         print("Retrieving context for RAG...")
#         # n = state.get("n_results", 3) 
#         context, _ = retrieve_context(
#             state["query"], 
#             # n_results=n,
#             sql_id=state.get("sql_id") if "sql_id" in state else None
#         )
#         print("Retrieved context:", context)
#         return {
#             "query": state["query"],
#             "sql_id": state.get("sql_id"),
#             "context": context,
#             # "results": results
#         }


#     prompt_runnable = RunnableLambda(
#         lambda state: [
#             SystemMessage(content=template),
#             HumanMessage(
#                 content=f"""
#     Retrieved Context:
#     {state['context']}

#     User Question:
#     {state['query']}
#     """
#             )
#         ]
#     )

#     llm_node= prompt_runnable | llm

#     graph = StateGraph(RAGState)

#     # graph.add_node("router", route_query)
#     graph.add_node("retriever", retrieval_node)
#     graph.add_node("llm", llm_node)
#     # graph.add_node("summary_retriever", summary_retrieval_node)
#     # graph.add_node("dataset_summary", dataset_summary_llm)


#     graph.set_entry_point("retriever")

#     # graph.add_conditional_edges(
#     #     "router",
#     #     lambda state: state["route"],
#     #     {
#     #         "rag": "retriever",
#     #         "dataset_summary": "summary_retriever"
#     #     }
#     # )


#     graph.add_edge("retriever", "llm")
#     # graph.add_edge("summary_retriever", "dataset_summary")  
#     graph.add_edge("llm", END)
#     # graph.add_edge("dataset_summary", END)

#     # graph= graph.compile()
#     checkpointer = MemorySaver()
#     print("checkpointer created:", checkpointer)
#     return graph.compile(checkpointer=checkpointer)
