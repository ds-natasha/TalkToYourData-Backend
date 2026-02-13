from fastapi import APIRouter
from pydantic import BaseModel
from fastapi.responses import StreamingResponse
from typing import Optional, AsyncGenerator
from uuid import uuid4
import json
import asyncio

from services.rag.graph import build_rag_graph
from utils.helper import serialise_ai_message_chunk
from langchain_core.messages import HumanMessage

router = APIRouter()

# ✅ Build graph ONCE
graph = build_rag_graph()


class ChatRequest(BaseModel):
    query: str
    category: Optional[str] = None  # Use query for RAG filtering by category


async def stream_answer_sse(
    query: str,
    upload_id: Optional[str],
    category: Optional[str],  # Add category argument
    config: dict,
    is_new_conversation: bool,
    new_checkpoint_id: Optional[str],
) -> AsyncGenerator[str, None]:

    # 🔹 Send checkpoint once
    if is_new_conversation and new_checkpoint_id:
        yield (
            f"data: {json.dumps({'type': 'checkpoint', 'checkpoint_id': new_checkpoint_id})}\n\n"
        )
        await asyncio.sleep(0)

    # ✅ Correct input state
    input_state = {
        "messages": [HumanMessage(content=query)],
        "upload_id": upload_id,
        "category": category, # Pass category to graph state
    }

    # ✅ Correct LangGraph call
    events = graph.astream_events(
        input_state,
        version="v1",
        config=config,
    )

    async for event in events:
        if event.get("event") != "on_chat_model_stream":
            continue

        chunk = event["data"]["chunk"]
        content = serialise_ai_message_chunk(chunk)

        if not content:
            continue

        yield (
            f"data: {json.dumps({'type': 'content', 'content': content})}\n\n"
        )



    yield f"data: {json.dumps({'type': 'end'})}\n\n"


@router.post("/chat/stream/{upload_id}")
async def chat_stream_endpoint(
    upload_id: Optional[str],
    request: ChatRequest,
    checkpoint_id: Optional[str] = None,
):
    """
    SSE endpoint to stream chat responses.
    Uses checkpoint_id to maintain conversation history.
    """

    is_new_conversation = checkpoint_id is None
    new_checkpoint_id = str(uuid4()) if is_new_conversation else None

    config = {
        "configurable": {
            "thread_id": new_checkpoint_id or checkpoint_id
        }
    }

    # If filtering by category, ignore upload_id (which might be a placeholder like "category")
    if request.category:
        upload_id = None

    print(f"DEBUG: RAG Endpoint received - content_id: {upload_id}, category: {request.category}")

    generator = stream_answer_sse(
        query=request.query,
        upload_id=upload_id,
        category=request.category, # Pass category from request
        config=config,
        is_new_conversation=is_new_conversation,
        new_checkpoint_id=new_checkpoint_id,
    )

    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# # from fastapi import APIRouter
# # from pydantic import BaseModel
# # from fastapi.responses import StreamingResponse
# # from typing import Optional, AsyncGenerator
# # from uuid import uuid4
# # import json
# # import asyncio

# # from services.rag.graph import build_rag_graph
# # from utils.helper import serialise_ai_message_chunk

# # router = APIRouter()


# # class ChatRequest(BaseModel):
# #     query: str


# # async def stream_answer_sse(
# #     query: str,
# #     upload_id: Optional[str],
# #     config: dict,
# #     is_new_conversation: bool,
# #     new_checkpoint_id: Optional[str],
# # ) -> AsyncGenerator[str, None]:

# #     # 🔴 Send checkpoint ONCE at conversation start
# #     if is_new_conversation and new_checkpoint_id:
# #         yield (
# #             f"data: {json.dumps({'type': 'checkpoint', 'checkpoint_id': new_checkpoint_id})}\n\n"
# #         )
# #         await asyncio.sleep(0)

# #     # ⚠️ Graph must support persistent state per thread_id
# #     graph = build_rag_graph()

# #     events = graph.astream_events(
# #         {
# #             "query": query,
# #             "sql_id": upload_id,
# #             "context": "",
# #             "answer": "",
# #         },
# #         version="v1",
# #         config=config,
# #     )

# #     async for event in events:
# #         if event.get("event") != "on_chat_model_stream":
# #             continue

# #         chunk = event["data"]["chunk"]
# #         content = serialise_ai_message_chunk(chunk)

# #         if not content:
# #             continue

# #         yield (
# #             f"data: {json.dumps({'type': 'content', 'content': content})}\n\n"
# #         )

# #         # Allow event loop to flush
# #         await asyncio.sleep(0.2)

# #     yield f"data: {json.dumps({'type': 'end'})}\n\n"


# # @router.post("/chat/stream/{upload_id}")
# # async def chat_stream_endpoint(
# #     upload_id: Optional[str],
# #     request: ChatRequest,
# #     checkpoint_id: Optional[str] = None,
# # ):
# #     """
# #     SSE endpoint to stream chat responses.
# #     Uses checkpoint_id to maintain conversation history.
# #     """

# #     is_new_conversation = checkpoint_id is None
# #     new_checkpoint_id = str(uuid4()) if is_new_conversation else None

# #     config = {
# #         "configurable": {
# #             "thread_id": new_checkpoint_id or checkpoint_id
# #         }
# #     }

# #     generator = stream_answer_sse(
# #         query=request.query,
# #         upload_id=upload_id,
# #         config=config,
# #         is_new_conversation=is_new_conversation,
# #         new_checkpoint_id=new_checkpoint_id,
# #     )

# #     return StreamingResponse(
# #         generator,
# #         media_type="text/event-stream",
# #         headers={
# #             "Cache-Control": "no-cache",
# #             "Connection": "keep-alive",
# #             "X-Accel-Buffering": "no",
# #         },
# #     )

