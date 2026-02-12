import os
from PyPDF2 import PdfReader
from services.aws_downloader import download_s3_file_to_temp
from services.chromadb import ChromaDBService

def process_pdf_from_s3(s3_key: str, sql_id: int, content_type: int):
    print("Processing PDF...")
    chroma = ChromaDBService()
    existing = chroma.collection.get(where={"sql_id": sql_id})

    if existing["ids"]:
        return "Already processed"
    
    print("Downloading PDF...")
    file_path = download_s3_file_to_temp(s3_key)
    reader = PdfReader(file_path)

    print("Extracting text...")
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        if text and text.strip():
            print(f"Saving page {i}...")
            chroma.add(
                doc_id=f"{sql_id}_page_{i}",
                text=text.strip(),
                metadata={
                    "sql_id": sql_id,
                    "content_type": content_type,
                    "source": s3_key
                }
            )
    print("Cleaning up...")
    os.remove(file_path)
    print("Done!")

