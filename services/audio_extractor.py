import subprocess
from pathlib import Path

def extract_audio(video_path: str, output_dir: str = "temp/audio") -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    audio_path = Path(output_dir) / (Path(video_path).stem + ".wav")

    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vn",               # no video
        "-acodec", "pcm_s16le",
        "-ar", "16000",      # sample rate
        "-ac", "1",          # mono
        str(audio_path)
    ]

    subprocess.run(cmd, check=True)
    return str(audio_path)
