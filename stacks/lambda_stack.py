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
        table: dynamodb.Table,
        matplotlib_layer_arn: str,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        # S3 bucket lives here so event notifications stay in the same stack,
        # avoiding the cross-stack cyclic reference CDK would otherwise create.
        self.bucket = s3.Bucket(
            self, "TestBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        matplotlib_layer = lambda_.LayerVersion.from_layer_version_arn(
            self, "MatplotlibLayer", matplotlib_layer_arn
        )

        # ── Size-tracking lambda ──────────────────────────────────────────
        self.size_tracking_fn = lambda_.Function(
            self, "SizeTrackingLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=lambda_.Code.from_asset("lambda/size_tracking"),
            environment={"TABLE_NAME": table.table_name},
            timeout=Duration.seconds(30),
        )
        table.grant_write_data(self.size_tracking_fn)
        self.bucket.grant_read(self.size_tracking_fn)

        # S3 event notifications → size-tracking lambda (same stack, no cycle)
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(self.size_tracking_fn),
        )
        self.bucket.add_event_notification(
            s3.EventType.OBJECT_REMOVED,
            s3n.LambdaDestination(self.size_tracking_fn),
        )

        # ── Plotting lambda ───────────────────────────────────────────────
        self.plotting_fn = lambda_.Function(
            self, "PlottingLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=lambda_.Code.from_asset("lambda/plotting"),
            layers=[matplotlib_layer],
            environment={
                "TABLE_NAME": table.table_name,
                "BUCKET_NAME": self.bucket.bucket_name,
            },
            timeout=Duration.seconds(60),
        )
        table.grant_read_data(self.plotting_fn)
        self.bucket.grant_read_write(self.plotting_fn)

        # Needed to list all S3 buckets when computing global max size
        self.plotting_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["s3:ListAllMyBuckets"],
                resources=["*"],
            )
        )
