import time
import hmac
import hashlib
import requests
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Load from env
LIBRARY_ID = os.getenv("BUNNY_LIBRARY_ID")
SIGNING_KEY = os.getenv("BUNNY_STREAM_ZONE_SIGNING_KEY")


def generate_bunny_signed_url(library_id: str, video_guid: str, signing_key: str, format: str = "source", expire_seconds: int = 3600) -> str:
    """
    Generate a signed URL to download video from Bunny.net (non-DRM).
    """
    expires = int(time.time()) + expire_seconds
    path = f"/{library_id}/{video_guid}/{format}"
    message = f"{path}{expires}".encode("utf-8")
    key = signing_key.encode("utf-8")
    token = hmac.new(key, message, hashlib.sha256).hexdigest()

    return (
        f"https://video.bunnycdn.com/library/{library_id}/videos/{video_guid}/{format}"
        f"?token={token}&expires={expires}"
    )


def download_bunny_video(video_guid: str, output_dir: str = "/tmp/bunny_videos", filename: str = None) -> str:
    """
    Download video using signed Bunny URL and save locally.

    Args:
        video_guid: Bunny video GUID.
        output_dir: Directory to save the video.
        filename: Optional custom filename.

    Returns:
        str: Full path to saved video file.
    """
    if not LIBRARY_ID or not SIGNING_KEY:
        raise ValueError("Missing Bunny credentials in environment variables.")

    Path(output_dir).mkdir(parents=True, exist_ok=True)
    file_name = filename or f"{video_guid}.mp4"
    save_path = os.path.join(output_dir, file_name)

    signed_url = generate_bunny_signed_url(LIBRARY_ID, video_guid, SIGNING_KEY)
    print(f"Downloading from: {signed_url}")

    response = requests.get(signed_url, stream=True)
    response.raise_for_status()

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    print(f"Downloaded successfully to {save_path}")
    return save_path



def download_bunny_source_file(api_key: str, library_id: str, video_guid: str):
    url = f"https://video.bunnycdn.com/library/{library_id}/videos/{video_guid}/download"
    headers = {
    "Accept": "*/*",
    "Authorization": f"Bearer {api_key}"
    }

    response = requests.get(url, headers=headers, stream=True)
    print(response)
    response.raise_for_status()

    output_dir = "/tmp/bunny_videos"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    file_name = f"{video_guid}.mp4"
    save_path = os.path.join(output_dir, file_name)

    with open(save_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

    print(f"Downloaded to {save_path}")
    return save_path
