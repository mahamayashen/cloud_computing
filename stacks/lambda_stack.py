"""
LambdaStack
-----------
Creates:
  1. S3 bucket (TestBucket) — the monitored bucket
  2. Size-tracking lambda — triggered by S3 events, records size to DynamoDB
  3. Plotting lambda — generates matplotlib chart of size history

The S3 bucket is co-located with the lambdas in the same stack to avoid
cross-stack cyclic references that CDK would create if S3 event notifications
referenced a lambda in a different stack.
"""

from aws_cdk import Stack, Duration, RemovalPolicy
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_s3_notifications as s3n
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_iam as iam
from constructs import Construct


class LambdaStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        table: dynamodb.Table,          # DynamoDB table from StorageStack
        matplotlib_layer_arn: str,       # ARN of pre-built matplotlib Lambda Layer
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        # ── S3 Bucket ───────────────────────────────────────────────────────
        # The bucket we monitor for size changes.
        # DESTROY + auto_delete_objects = bucket and all its contents are
        # deleted when the stack is destroyed (clean demo teardown).
        self.bucket = s3.Bucket(
            self, "TestBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # Import the external matplotlib layer so the plotting lambda can
        # use matplotlib without bundling it in the deployment package.
        matplotlib_layer = lambda_.LayerVersion.from_layer_version_arn(
            self, "MatplotlibLayer", matplotlib_layer_arn
        )

        # ── Size-tracking Lambda ────────────────────────────────────────────
        # Triggered automatically by S3 events (object created/deleted).
        # Calculates total bucket size and object count, then writes a
        # timestamped record to DynamoDB.
        self.size_tracking_fn = lambda_.Function(
            self, "SizeTrackingLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=lambda_.Code.from_asset("lambda/size_tracking"),
            environment={"TABLE_NAME": table.table_name},
            timeout=Duration.seconds(30),
        )
        table.grant_write_data(self.size_tracking_fn)    # Permission: write to DynamoDB
        self.bucket.grant_read(self.size_tracking_fn)     # Permission: list/read S3 objects

        # Wire S3 event notifications to trigger the size-tracking lambda.
        # Both object creation and deletion events are captured.
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(self.size_tracking_fn),
        )
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_REMOVED,
            s3n.LambdaDestination(self.size_tracking_fn),
        )

        # ── Plotting Lambda ─────────────────────────────────────────────────
        # Called via API Gateway. Reads size history from DynamoDB, generates
        # a matplotlib line chart, and saves the PNG plot to S3.
        self.plotting_fn = lambda_.Function(
            self, "PlottingLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=lambda_.Code.from_asset("lambda/plotting"),
            layers=[matplotlib_layer],                    # Provides matplotlib
            environment={
                "TABLE_NAME": table.table_name,
                "BUCKET_NAME": self.bucket.bucket_name,
            },
            timeout=Duration.seconds(60),
        )
        table.grant_read_data(self.plotting_fn)           # Permission: read from DynamoDB
        self.bucket.grant_read_write(self.plotting_fn)    # Permission: save plot to S3

        # Additional permission: list all S3 buckets in the account.
        # Needed to compute the global maximum size across ALL buckets.
        self.plotting_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:ListAllMyBuckets"],
                resources=["*"],
            )
        )
