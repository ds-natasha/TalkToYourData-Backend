# from fastapi import APIRouter, Request
# from services.chat import ChatService
# from utils.helper import generate_aws_temporary_url
# from fastapi import FastAPI, HTTPException
# from fastapi.responses import StreamingResponse

# import requests

# router = APIRouter()
# chat_service = ChatService()

# @router.post("/")
# async def chat(payload: dict, request: Request):
#     print("Received payload:", payload)
#     query = payload.get("query")
#     history = payload.get("history", [])
#     return {"response": await chat_service.chat(query, history)}

# @router.get("/media/stream")
# def stream_media(key: str):
#     """
#     Secure route:
#     - Client sends object key ONLY
#     - Server fetches file internally using presigned URL
#     - Stream file back to client without exposing S3
#     """

#     try:
#         # generate temporary signed link
#         presigned_url = generate_aws_temporary_url(key)

#         # stream content from S3
#         s3_response = requests.get(presigned_url, stream=True)

#         if s3_response.status_code != 200:
#             raise HTTPException(404, "File not found")

#         # detect content type from headers
#         content_type = s3_response.headers.get("Content-Type", "application/octet-stream")

#         return StreamingResponse(
#             s3_response.iter_content(chunk_size=1024 * 1024),
#             media_type=content_type,
#             headers={
#                 "Content-Disposition": f"inline; filename={key.split('/')[-1]}"
#             }
#         )

#     except Exception as e:
#         raise HTTPException(500, f"Error streaming file: {str(e)}")