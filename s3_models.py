import os
import sys
import boto3
from dotenv import load_dotenv

load_dotenv()
bucket = os.getenv("S3_BUCKET")
s3 = boto3.client("s3", region_name=os.getenv("AWS_REGION"))

if sys.argv[1] == "upload":
    for name in os.listdir("models"):
        s3.upload_file("models/" + name, bucket, "models/" + name)
        print("uploaded", name)
else:
    os.makedirs("models", exist_ok=True)
    for item in s3.list_objects_v2(Bucket=bucket, Prefix="models/").get("Contents", []):
        name = item["Key"].split("/")[-1]
        if name:
            s3.download_file(bucket, item["Key"], "models/" + name)
            print("downloaded", name)