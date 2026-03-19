"""
CDK App Entry Point
-------------------
Instantiates and wires together three stacks in dependency order:
  StorageStack → LambdaStack → ApiStack

Each stack receives references to resources it depends on via constructor
parameters. CDK automatically creates CloudFormation exports/imports for
cross-stack references.
"""

import aws_cdk as cdk
from stacks.storage_stack import StorageStack
from stacks.lambda_stack import LambdaStack
from stacks.api_stack import ApiStack

app = cdk.App()

# Read the matplotlib Lambda Layer ARN from cdk.json context.
# This pre-built layer provides matplotlib for the plotting lambda.
matplotlib_layer_arn = app.node.try_get_context("matplotlib_layer_arn")
if not matplotlib_layer_arn or matplotlib_layer_arn == "REPLACE_WITH_YOUR_MATPLOTLIB_LAYER_ARN":
    raise ValueError(
        "Please set 'matplotlib_layer_arn' in cdk.json context "
        "or pass it via: cdk deploy -c matplotlib_layer_arn=<ARN>"
    )

# All stacks deploy to us-east-1
env = cdk.Environment(region="us-east-1")

# Stack 1: DynamoDB table for storing bucket size history
storage_stack = StorageStack(app, "StorageStack", env=env)

# Stack 2: S3 bucket + size-tracking lambda + plotting lambda
# Receives the DynamoDB table from StorageStack
lambda_stack = LambdaStack(
    app, "LambdaStack",
    table=storage_stack.table,
    matplotlib_layer_arn=matplotlib_layer_arn,
    env=env,
)
lambda_stack.add_dependency(storage_stack)  # Must deploy StorageStack first

# Stack 3: API Gateway (REST API) + driver lambda
# Receives the plotting lambda and S3 bucket from LambdaStack
api_stack = ApiStack(
    app, "ApiStack",
    plotting_fn=lambda_stack.plotting_fn,
    bucket=lambda_stack.bucket,
    env=env,
)
api_stack.add_dependency(lambda_stack)  # Must deploy LambdaStack first

# Synthesize CloudFormation templates for all stacks
app.synth()
