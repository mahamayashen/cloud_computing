import os
import boto3
import time
import urllib.request
import json

BUCKET_NAME = os.environ["BUCKET_NAME"]
PLOT_API_URL = os.environ["PLOT_API_URL"]

s3_client = boto3.client("s3")


def lambda_handler(event, context):
    # Step 1: Create assignment1.txt (19 bytes)
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="assignment1.txt",
        Body="Empty Assignment 1",
    )
    print("Created assignment1.txt (19 bytes)")
    time.sleep(2)

    # Step 2: Update assignment1.txt (28 bytes)
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="assignment1.txt",
        Body="Empty Assignment 2222222222",
    )
    print("Updated assignment1.txt (28 bytes)")
    time.sleep(2)

    # Step 3: Delete assignment1.txt (0 bytes)
    s3_client.delete_object(
        Bucket=BUCKET_NAME,
        Key="assignment1.txt",
    )
    print("Deleted assignment1.txt (0 bytes)")
    time.sleep(2)

    # Step 4: Create assignment2.txt (2 bytes)
    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="assignment2.txt",
        Body="33",
    )
    print("Created assignment2.txt (2 bytes)")
    time.sleep(2)

    # Step 5: Call the plotting lambda via REST API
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
