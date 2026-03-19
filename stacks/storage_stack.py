"""
StorageStack
------------
Creates the DynamoDB table that stores S3 bucket size history.

Schema:
  - Partition key: BucketName (String) — which bucket was measured
  - Sort key: Timestamp (String, ISO 8601) — when the measurement was taken

Each item also stores TotalSize and ObjectCount attributes.
"""

from aws_cdk import Stack, RemovalPolicy
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct


class StorageStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        # DynamoDB table: stores one row per size measurement event.
        # Partition key = BucketName allows querying all history for a specific bucket.
        # Sort key = Timestamp allows range queries (e.g., "last 10 seconds").
        # PAY_PER_REQUEST = no capacity planning needed (scales automatically).
        # DESTROY = table is deleted when the stack is destroyed (for easy cleanup).
        self.table = dynamodb.Table(
            self, "SizeHistoryTable",
            table_name="S3-object-size-history",
            partition_key=dynamodb.Attribute(
                name="BucketName",
                type=dynamodb.AttributeType.STRING,
            ),
            sort_key=dynamodb.Attribute(
                name="Timestamp",
                type=dynamodb.AttributeType.STRING,
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Global Secondary Index: partition by Timestamp instead of BucketName.
        # Enables querying across ALL buckets for a specific time range.
        self.table.add_global_secondary_index(
            index_name="Timestamp-index",
            partition_key=dynamodb.Attribute(
                name="Timestamp",
                type=dynamodb.AttributeType.STRING,
            ),
        )
