"""
ApiStack
--------
Creates:
  1. REST API Gateway — exposes GET /plot endpoint that triggers the plotting lambda
  2. Driver lambda — orchestrates the demo workflow (manually invoked)

Outputs:
  - PlottingApiUrl: the full URL for the GET /plot endpoint
  - DriverLambdaName: the driver lambda function name (for manual invocation)
"""

from aws_cdk import Stack, Duration, CfnOutput
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_apigateway as apigw
from constructs import Construct


class ApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        plotting_fn: lambda_.Function,   # Plotting lambda from LambdaStack
        bucket: s3.Bucket,               # S3 bucket from LambdaStack
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        # ── REST API Gateway ────────────────────────────────────────────────
        # Creates a REST API with a /plot resource.
        # GET /plot → invokes the plotting lambda via LambdaIntegration.
        # Deployed to the "prod" stage.
        api = apigw.RestApi(
            self, "PlottingApi",
            deploy_options=apigw.StageOptions(stage_name="prod"),
        )
        plot_resource = api.root.add_resource("plot")   # /plot path
        plot_resource.add_method(
            "GET",                                       # HTTP GET method
            apigw.LambdaIntegration(plotting_fn),        # Forward to plotting lambda
        )

        # ── Driver Lambda ───────────────────────────────────────────────────
        # Manually invoked to run the full demo workflow:
        #   1. Create/update/delete objects in S3 (triggers size-tracking)
        #   2. Call GET /plot API to generate the chart
        # Timeout is 120s because it waits between S3 operations.
        driver_fn = lambda_.Function(
            self, "DriverLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=lambda_.Code.from_asset("lambda/driver"),
            environment={
                "BUCKET_NAME": bucket.bucket_name,       # Which bucket to manipulate
                "PLOT_API_URL": f"{api.url}plot",         # Full URL: https://xxx/prod/plot
            },
            timeout=Duration.seconds(120),
        )
        bucket.grant_read_write(driver_fn)  # Permission: put/delete objects in S3

        # CloudFormation outputs — shown after `cdk deploy`
        CfnOutput(self, "PlottingApiUrl", value=f"{api.url}plot")
        CfnOutput(self, "DriverLambdaName", value=driver_fn.function_name)
