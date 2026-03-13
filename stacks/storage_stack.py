from aws_cdk import Stack, RemovalPolicy
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct


class StorageStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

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

        # GSI: allows querying across all buckets by Timestamp
        self.table.add_global_secondary_index(
            index_name="Timestamp-index",
            partition_key=dynamodb.Attribute(
                name="Timestamp",
                type=dynamodb.AttributeType.STRING,
            ),
        )
