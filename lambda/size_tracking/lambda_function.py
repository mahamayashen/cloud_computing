"""
Size-Tracking Lambda
--------------------
Triggered automatically by S3 event notifications (OBJECT_CREATED, OBJECT_REMOVED).

When an object is added or deleted in the monitored S3 bucket, this lambda:
  1. Lists all objects in the bucket to compute total size and count
  2. Writes a timestamped record to the DynamoDB table

This creates a historical log of bucket size over time.
"""

import os
import boto3
from datetime import datetime, timezone

# Environment variable set by CDK (from LambdaStack)
TABLE_NAME = os.environ["TABLE_NAME"]  # DynamoDB table name

# Initialize AWS clients outside the handler for connection reuse across invocations
s3_client = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


def lambda_handler(event, context):
    # Extract the bucket name from the S3 event notification payload.
    # The event contains a Records array with details about each S3 event.
    bucket_name = event["Records"][0]["s3"]["bucket"]["name"]

    # Compute the current total size and object count of the entire bucket.
    # Uses a paginator to handle buckets with more than 1000 objects.
    total_size = 0
    total_count = 0
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket_name):
        for obj in page.get("Contents", []):
            total_size += obj["Size"]
            total_count += 1

    # Record the current UTC timestamp in ISO 8601 format
    timestamp = datetime.now(timezone.utc).isoformat()

    # Write the size snapshot to DynamoDB.
    # Each record captures: which bucket, when, how big, how many objects.
    table.put_item(
        Item={
            "BucketName": bucket_name,      # Partition key
            "Timestamp": timestamp,          # Sort key
            "TotalSize": total_size,         # Total bytes across all objects
            "ObjectCount": total_count,      # Number of objects in bucket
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
