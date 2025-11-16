# src/pipelines/helpers/s3_helpers.py
import os
import logging
import boto3

S3_BUCKET = os.getenv("S3_BUCKET")

s3 = boto3.client("s3")

def download_to_tmp(s3_key: str, local_path: str):
    if not S3_BUCKET:
        raise ValueError("S3_BUCKET env is not set")

    logging.info(f"⬇️ Download from S3 s3://{S3_BUCKET}/{s3_key} -> {local_path}")
    s3.download_file(S3_BUCKET, s3_key, local_path)
