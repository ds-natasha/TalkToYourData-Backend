import time
import hashlib
from typing import Optional
from dotenv import load_dotenv
import os
import boto3
from botocore.client import Config

load_dotenv()

aws_access_key = os.getenv("AWS_ACCESS_KEY_ID")
aws_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
region_name = os.getenv("AWS_DEFAULT_REGION")
library_id = os.getenv("BUNNY_LIBRARY_ID")
signing_key = os.getenv("BUNNY_STREAM_ZONE_SIGNING_KEY")
bucket_name = os.getenv("AWS_BUCKET")

s3_client = boto3.client(
    's3',
    aws_access_key_id=aws_access_key,
    aws_secret_access_key=aws_secret_key,
    region_name=region_name,
    config=Config(signature_version='s3v4')
    )

def generate_signed_url_from_episode(guid: str) -> str:
    """
    Generate a signed Bunny Stream iframe URL.


    :param guid: Bunny Stream video GUID
    :param library_id: Bunny Stream library ID
    :param signing_key: Bunny Stream zone signing key
    :param expires_in_seconds: How long the signed URL is valid
    :return: Signed iframe URL
    """


    if not guid:
        raise ValueError("Episode does not have a Bunny GUID.")


    # Expiration timestamp
    expires = int(time.time()) + 50


    # Must match PHP: signingKey + guid + expires
    string_to_hash = f"{signing_key}{guid}{expires}"


    # Generate SHA256 hash
    token = hashlib.sha256(string_to_hash.encode('utf-8')).hexdigest()


    # Return signed URL
    return f"https://iframe.mediadelivery.net/embed/{library_id}/{guid}?token={token}&expires={expires}"


def generate_aws_temporary_url(media_url: str) -> str:
    """
    Generate a temporary AWS S3 pre-signed URL equivalent to Laravel's Storage::disk('s3')->temporaryUrl().


    :param s3_client: boto3 S3 client instance
    :param bucket_name: Name of the S3 bucket
    :param media_url: Path/key of the S3 object
    :param expires_in_seconds: Expiry duration (default 1 hour)
    :return: Pre-signed URL
    """

    if not media_url:
        raise ValueError("media_url is required to generate a temporary AWS link.")


    return s3_client.generate_presigned_url(
        ClientMethod='get_object',
        Params={'Bucket': bucket_name, 'Key': media_url},
        ExpiresIn=3600
    )



from langchain_core.messages import  AIMessageChunk

def serialise_ai_message_chunk(chunk): 
    if(isinstance(chunk, AIMessageChunk)):
        return chunk.content
    else:
        raise TypeError(
            f"Object of type {type(chunk).__name__} is not correctly formatted for serialisation"
        )
        
        