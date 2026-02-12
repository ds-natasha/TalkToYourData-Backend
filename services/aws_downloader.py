import os
import boto3
import tempfile
from dotenv import load_dotenv

load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION")
AWS_BUCKET = os.getenv("AWS_BUCKET")


def download_s3_file_to_temp(media_key: str) -> str:
    """
    Downloads the given S3 key (media_url) to a local temp file.
    Returns the full local path.
    """
    print(f"Downloading media from S3...")
    s3 = boto3.client(
        "s3",
        region_name=AWS_REGION,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )

    filename = os.path.basename(media_key)
    temp_dir = tempfile.mkdtemp(prefix="media_")
    local_path = os.path.join(temp_dir, filename)

    s3.download_file(Bucket=AWS_BUCKET, Key=media_key, Filename=local_path)

    return local_path
