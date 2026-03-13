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
        plotting_fn: lambda_.Function,
        bucket: s3.Bucket,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)

        # ── REST API → plotting lambda ────────────────────────────────────
        api = apigw.RestApi(
            self, "PlottingApi",
            deploy_options=apigw.StageOptions(stage_name="prod"),
        )
        plot_resource = api.root.add_resource("plot")
        plot_resource.add_method(
            "GET",
            apigw.LambdaIntegration(plotting_fn),
        )

        # ── Driver lambda ─────────────────────────────────────────────────
        driver_fn = lambda_.Function(
            self, "DriverLambda",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=lambda_.Code.from_asset("lambda/driver"),
            environment={
                "BUCKET_NAME": bucket.bucket_name,
                "PLOT_API_URL": f"{api.url}plot",
            },
            timeout=Duration.seconds(120),
        )
        bucket.grant_read_write(driver_fn)

        CfnOutput(self, "PlottingApiUrl", value=f"{api.url}plot")
        CfnOutput(self, "DriverLambdaName", value=driver_fn.function_name)
