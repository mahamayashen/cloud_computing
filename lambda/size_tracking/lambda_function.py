import os
import boto3
from datetime import datetime, timezone

TABLE_NAME = os.environ["TABLE_NAME"]

s3_client = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


def lambda_handler(event, context):
    bucket_name = event["Records"][0]["s3"]["bucket"]["name"]

    # Compute total size and count of all objects in the bucket
    total_size = 0
    total_count = 0
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name):
        for obj in page.get("Contents", []):
            total_size += obj["Size"]
            total_count += 1

    timestamp = datetime.now(timezone.utc).isoformat()

    table.put_item(
        Item={
            "BucketName": bucket_name,
            "Timestamp": timestamp,
            "TotalSize": total_size,
            "ObjectCount": total_count,
        }
    )

    return {
        "statusCode": 200,
        "body": {
            "bucket": bucket_name,
            "total_size": total_size,
            "object_count": total_count,
            "timestamp": timestamp,
        },
    }
