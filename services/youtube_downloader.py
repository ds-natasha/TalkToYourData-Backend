import os
import yt_dlp
import uuid

def download_youtube_audio(url: str, output_dir: str = "temp") -> str:
    """
    Downloads audio from a YouTube video using yt-dlp.
    Returns the path to the downloaded audio file.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    filename = f"{uuid.uuid4()}"
    output_template = os.path.join(output_dir, f"{filename}.%(ext)s")
    
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': output_template,
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'quiet': True,
        'no_warnings': True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    # The file will be saved with .mp3 extension due to postprocessor
    final_path = os.path.join(output_dir, f"{filename}.mp3")
    
    if not os.path.exists(final_path):
        raise FileNotFoundError(f"Failed to download audio to {final_path}")
        
    return final_path
