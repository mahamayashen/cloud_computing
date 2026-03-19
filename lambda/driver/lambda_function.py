"""
Driver Lambda
-------------
Orchestrates the demo workflow when manually invoked.
Simulates a series of S3 operations (create, update, delete) that trigger
the size-tracking lambda, then calls the plotting API to generate a chart.

Workflow:
  1. Create assignment1.txt (18 bytes)  → triggers size-tracking
  2. Update assignment1.txt (28 bytes)  → triggers size-tracking
  3. Delete assignment1.txt             → triggers size-tracking
  4. Create assignment2.txt (2 bytes)   → triggers size-tracking
  5. Call GET /plot API                  → generates and saves chart

Each step has a 2-second delay to ensure S3 events are processed
and DynamoDB records are written before the next operation.
"""

import os
import boto3
import time
import urllib.request
import json

# Environment variables set by CDK (from ApiStack)
BUCKET_NAME = os.environ["BUCKET_NAME"]    # S3 bucket to manipulate
PLOT_API_URL = os.environ["PLOT_API_URL"]  # API Gateway URL: GET /plot

s3_client = boto3.client("s3")


def lambda_handler(event, context):
    # Step 1: Create assignment1.txt (18 bytes)
    # This triggers the size-tracking lambda via S3 OBJECT_CREATED event
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="assignment1.txt",
        Body="Empty Assignment 1",
    )
    print("Created assignment1.txt (18 bytes)")
    time.sleep(5)  # Wait for S3 event → size-tracking lambda → DynamoDB write

    # Step 2: Update assignment1.txt (28 bytes)
    # Overwrites the file with larger content; triggers another S3 event
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="assignment1.txt",
        Body="Empty Assignment 2222222222",
    )
    print("Updated assignment1.txt (28 bytes)")
    time.sleep(5)

    # Step 3: Delete assignment1.txt
    # Triggers S3 OBJECT_REMOVED event; bucket size drops to 0
    s3_client.delete_object(
        Bucket=BUCKET_NAME,
        Key="assignment1.txt",
    )
    print("Deleted assignment1.txt (0 bytes)")
    time.sleep(5)

    # Step 4: Create assignment2.txt (2 bytes)
    # Triggers another OBJECT_CREATED event; bucket size = 2 bytes
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="assignment2.txt",
        Body="33",
    )
    print("Created assignment2.txt (2 bytes)")
    time.sleep(5)

    # Step 5: Call the plotting API via REST API Gateway
    # This invokes the plotting lambda, which reads DynamoDB and generates a chart
    req = urllib.request.Request(PLOT_API_URL, method="GET")
    with urllib.request.urlopen(req) as resp:
        plot_response = json.loads(resp.read().decode())

    print(f"Plotting API response: {plot_response}")

    return {
        "statusCode": 200,
        "body": {
            "message": "Driver completed all operations",
            "plot_response": plot_response,
        },
    }
