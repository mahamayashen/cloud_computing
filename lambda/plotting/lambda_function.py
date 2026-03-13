import os
import boto3
import json
import io
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

TABLE_NAME = os.environ["TABLE_NAME"]
BUCKET_NAME = os.environ["BUCKET_NAME"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
s3_client = boto3.client("s3")


def lambda_handler(event, context):
    now = datetime.now(timezone.utc)
    ten_seconds_ago = (now - timedelta(seconds=10)).isoformat()

    # Query TestBucket items from the last 10 seconds (query, not scan)
    response = table.query(
        KeyConditionExpression="BucketName = :bn AND #ts >= :start",
        ExpressionAttributeNames={"#ts": "Timestamp"},
        ExpressionAttributeValues={
            ":bn": BUCKET_NAME,
            ":start": ten_seconds_ago,
        },
    )
    items = response["Items"]

    timestamps = []
    sizes = []
    for item in items:
        timestamps.append(datetime.fromisoformat(item["Timestamp"]))
        sizes.append(int(item["TotalSize"]))

    # Find the maximum size any bucket has ever reached.
    # We cannot scan, so we list all S3 buckets in the account
    # and query each one's partition for its max TotalSize.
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

    # Plot
    fig, ax = plt.subplots(figsize=(10, 6))

    if timestamps and sizes:
        ax.plot(timestamps, sizes, marker="o", linestyle="-", label=f"{BUCKET_NAME} size")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
        fig.autofmt_xdate()

    # Horizontal line for global max
    ax.axhline(y=global_max_size, color="r", linestyle="--", label=f"Global max ({global_max_size} bytes)")

    ax.set_xlabel("Timestamp (UTC)")
    ax.set_ylabel("Size (bytes)")
    ax.set_title(f"Bucket Size Over Last 10 Seconds - {BUCKET_NAME}")
    ax.legend()
    ax.grid(True)

    # Save plot to buffer and upload to S3
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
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
