import aws_cdk as cdk
from stacks.storage_stack import StorageStack
from stacks.lambda_stack import LambdaStack
from stacks.api_stack import ApiStack

app = cdk.App()

matplotlib_layer_arn = app.node.try_get_context("matplotlib_layer_arn")
if not matplotlib_layer_arn or matplotlib_layer_arn == "REPLACE_WITH_YOUR_MATPLOTLIB_LAYER_ARN":
    raise ValueError(
        "Please set 'matplotlib_layer_arn' in cdk.json context "
        "or pass it via: cdk deploy -c matplotlib_layer_arn=<ARN>"
    )

env = cdk.Environment(region="us-east-1")

storage_stack = StorageStack(app, "StorageStack", env=env)

lambda_stack = LambdaStack(
    app, "LambdaStack",
    table=storage_stack.table,
    matplotlib_layer_arn=matplotlib_layer_arn,
    env=env,
)
lambda_stack.add_dependency(storage_stack)

api_stack = ApiStack(
    app, "ApiStack",
    plotting_fn=lambda_stack.plotting_fn,
    bucket=lambda_stack.bucket,
    env=env,
)
api_stack.add_dependency(lambda_stack)

app.synth()
