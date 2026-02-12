import uuid
import shutil
from moviepy import VideoFileClip, AudioFileClip
from openai import OpenAI
from dotenv import load_dotenv
import mimetypes
import os
from faster_whisper import WhisperModel
from services.rag.llm import llm 
from langchain_core.messages import HumanMessage
import torch
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np

load_dotenv()

# OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
# Use GPU if available, otherwise CPU with optimization
device = "cuda" if torch.cuda.is_available() else "cpu"
compute_type = "float16" if device == "cuda" else "int8"

print(f"[INFO] Using device: {device}, compute_type: {compute_type}")

whisper_model = WhisperModel(
    "small",        # Smaller model for speed (base / small / medium / large-v3)
    device=device,   # Use GPU if available
    compute_type=compute_type
)


# client = OpenAI(api_key=OPENAI_API_KEY)

TEMP_DIR = "temp_chunks"
os.makedirs("temp_chunks", exist_ok=True)

CHUNK_DURATION_MS = 30000  # 30 seconds per chunk (increased from 6s for efficiency)


def extract_transcript_chunks(media_path: str) -> list[str]:
    print(f"\n[INFO] Starting transcript extraction for: {media_path}")
    
    # Determine if file is audio or video
    mime, _ = mimetypes.guess_type(media_path)
    is_audio = mime and mime.startswith("audio")

    temp_dir = "temp_chunks"
    os.makedirs(temp_dir, exist_ok=True)

    audio_path = os.path.join(TEMP_DIR, f"audio_{uuid.uuid4()}.mp3")

    try:
        # -------------------------------------------
        # CASE 1: AUDIO FILE – use AudioFileClip only
        # -------------------------------------------
        if is_audio:
            print("[INFO] Detected audio file. Converting to consistent format...")
            audio_clip = AudioFileClip(media_path)
            audio_clip.write_audiofile(audio_path)
            audio_clip.close()
            print("[INFO] Audio format conversion complete.")

        # -------------------------------------------
        # CASE 2: VIDEO FILE – extract audio first
        # -------------------------------------------
        else:
            print("[INFO] Detected video file. Extracting audio...")
            video = VideoFileClip(media_path)
            video.audio.write_audiofile(audio_path)
            video.reader.close()
            video.close()
            print("[INFO] Audio extraction complete.")

        # -------------------------------------------
        # Optimized: Process chunks in parallel
        # -------------------------------------------
        audio_clip = AudioFileClip(audio_path)
        duration = audio_clip.duration
        chunk_duration_sec = CHUNK_DURATION_MS / 1000
        chunk_count = int(duration // chunk_duration_sec) + 1
        
        transcripts = [None] * chunk_count  # Pre-allocate for ordering
        print(f"[INFO] Splitting audio into {chunk_count} chunks of {chunk_duration_sec}s each...")
        
        def transcribe_chunk(args):
            """Transcribe a single chunk and return (index, text)"""
            i, start, end, audio_clip = args
            try:
                chunk = audio_clip.subclipped(start, end)
                chunk_path = os.path.join(TEMP_DIR, f"chunk_{uuid.uuid4()}.mp3")
                
                # Write chunk silently (no verbose parameter in newer MoviePy)
                chunk.write_audiofile(chunk_path, logger=None)
                
                # Transcribe with Whisper
                segments, _ = whisper_model.transcribe(
                    chunk_path,
                    beam_size=3,  # Reduced for speed
                    vad_filter=True,
                    language="en"  # Specify language for speed
                )
                
                chunk_text = " ".join(segment.text for segment in segments)
                
                # Cleanup
                os.remove(chunk_path)
                
                print(f"[INFO] Transcribed chunk {i + 1}/{chunk_count}")
                return (i, chunk_text)
            except Exception as e:
                print(f"[ERROR] Chunk {i} failed: {e}")
                import traceback
                traceback.print_exc()
                return (i, "")
        
        # Prepare chunk arguments
        chunk_args = []
        for i in range(chunk_count):
            start = i * chunk_duration_sec
            end = min((i + 1) * chunk_duration_sec, duration)
            
            if start >= end:
                continue
            
            chunk_args.append((i, start, end, audio_clip))
        
        # Process chunks in parallel (4 workers)
        max_workers = min(4, chunk_count)
        print(f"[INFO] Processing {chunk_count} chunks with {max_workers} workers...")
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(transcribe_chunk, args): i for i, args in enumerate(chunk_args)}
            
            for future in as_completed(futures):
                try:
                    chunk_idx, chunk_text = future.result()
                    transcripts[chunk_idx] = chunk_text
                except Exception as e:
                    print(f"[ERROR] Thread failed: {e}")
        
        audio_clip.close()
        
        # Filter out None values and join
        transcripts = [t for t in transcripts if t is not None]
    finally:
        # ---- CLEANUP WHOLE TEMP DIRECTORY ----
        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
            print("[INFO] Cleaned up temporary chunk directory.")

    return transcripts




def enhance_transcript(text: str) -> str:
    """
    Enhances transcript quality using GPT-4.1
    """
    # print("[INFO] Enhancing transcript chunk with GPT-4.1...")
    prompt = f"""
    Improve the following transcript:
    - Fix grammatical errors
    - Remove filler words like "um", "uh", "you know", "like", "I mean", etc.
    - Maintain original meaning and wording as much as possible
    - Do NOT rephrase or rewrite—only clean lightly.
    - Do not add, remove, or summarize any information
    - Correct sentence boundaries and punctuation
    - Output only the corrected transcript.
    - Do not add explanations, comments, alternatives, or AI-generated remarks.

    Transcript:
    {text}
    """

    # response = client.chat.completions.create(
    #     model="gpt-4.1",
    #     messages=[{"role": "user", "content": prompt}]
    # )
    response = llm.invoke(
        [HumanMessage(content=prompt)]
    )

    # return response.choices[0].message.content
    return response.content



def process_video_and_generate_final_transcript(media_path: str) -> str:
    """
    1. Extract raw transcripts (chunks)
    2. Enhance each chunk (disabled for now due to LLM issues)
    3. Combine final transcript
    4. (DB save skipped for now)
    """

    print("\n[+] Starting full transcript generation process...")
    raw_chunks = extract_transcript_chunks(media_path)
    print(f"[+] Extracted {len(raw_chunks)} raw chunks from media.")

    # Skip enhancement due to LLM timeout issues
    # Use raw chunks directly
    print("[+] Using raw chunks (skipping enhancement)...")
    enhanced_chunks = raw_chunks
    
    final_transcript = "\n".join(enhanced_chunks)
    print("[+] Final transcript assembled.")

    return final_transcript

def get_transcript(record):
    if record.transcript_path:
        with open(record.transcript_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    return record.transcript or ""