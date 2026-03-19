"""
Plotting Lambda
---------------
Invoked via API Gateway (GET /plot).

Generates a matplotlib line chart showing:
  - Bucket size over the last 10 seconds (blue line with markers)
  - Global maximum size across ALL buckets in the account (red dashed line)

The chart is saved as a PNG image to the S3 bucket at key "plot".
"""

import os
import boto3
import json
import io
from datetime import datetime, timedelta, timezone

# Use the non-interactive "Agg" backend since there's no display in Lambda
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# Environment variables set by CDK (from LambdaStack)
TABLE_NAME = os.environ["TABLE_NAME"]    # DynamoDB table name
BUCKET_NAME = os.environ["BUCKET_NAME"]  # S3 bucket name (also where plot is saved)

# Initialize AWS clients outside handler for connection reuse
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
s3_client = boto3.client("s3")


def lambda_handler(event, context):
    now = datetime.now(timezone.utc)
    time_window_ago = (now - timedelta(seconds=30)).isoformat()

    # ── Step 1: Query recent data points ────────────────────────────────
    # Query DynamoDB for TestBucket's size history from the last 30 seconds.
    # Uses a key condition (not scan) for efficient partition+sort key lookup.
    # "#ts" is an alias because "Timestamp" is a DynamoDB reserved word.
    response = table.query(
        KeyConditionExpression="BucketName = :bn AND #ts >= :start",
        ExpressionAttributeNames={"#ts": "Timestamp"},
        ExpressionAttributeValues={
            ":bn": BUCKET_NAME,
            ":start": time_window_ago,
        },
    )
    items = response["Items"]

    # Extract timestamps and sizes for plotting
    timestamps = []
    sizes = []
    for item in items:
        timestamps.append(datetime.fromisoformat(item["Timestamp"]))
        sizes.append(int(item["TotalSize"]))

    # ── Step 2: Compute global maximum size ─────────────────────────────
    # Find the maximum size ANY bucket in the account has ever reached.
    # Strategy: list all S3 buckets, then query each bucket's partition
    # in DynamoDB to find the max TotalSize across all records.
    all_buckets_response = s3_client.list_buckets()
    all_bucket_names = [b["Name"] for b in all_buckets_response["Buckets"]]

    global_max_size = 0
    for bn in all_bucket_names:
        resp = table.query(
            KeyConditionExpression="BucketName = :bn",
            ExpressionAttributeValues={":bn": bn},
        )
        for it in resp.get("Items", []):
            size = int(it["TotalSize"])
            if size > global_max_size:
                global_max_size = size

    # ── Step 3: Generate the chart ──────────────────────────────────────
    fig, ax = plt.subplots(figsize=(10, 6))

    # Plot bucket size trend line (blue with circle markers)
    if timestamps and sizes:
        ax.plot(timestamps, sizes, marker="o", linestyle="-", label=f"{BUCKET_NAME} size")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
        fig.autofmt_xdate()  # Rotate x-axis labels to avoid overlap

    # Red dashed horizontal line showing the global max across all buckets
    ax.axhline(y=global_max_size, color="r", linestyle="--", label=f"Global max ({global_max_size} bytes)")

    ax.set_xlabel("Timestamp (UTC)")
    ax.set_ylabel("Size (bytes)")
    ax.set_title(f"Bucket Size Over Last 30 Seconds - {BUCKET_NAME}")
    ax.legend()
    ax.grid(True)

    # ── Step 4: Save plot to S3 ─────────────────────────────────────────
    # Render the chart to an in-memory PNG buffer, then upload to S3.
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)  # Free memory
    buf.seek(0)

    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key="plot",
        Body=buf.getvalue(),
        ContentType="image/png",
    )

    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "Plot generated and stored in S3",
            "bucket": BUCKET_NAME,
            "key": "plot",
            "data_points": len(timestamps),
            "global_max_size": global_max_size,
        }),
    }
