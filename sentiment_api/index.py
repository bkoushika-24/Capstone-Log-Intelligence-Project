import boto3
import json

dynamodb = boto3.client("dynamodb", region_name="us-east-1")

def lambda_handler(event, context):
    response = dynamodb.scan(TableName="query_logs")

    items = []
    for item in response["Items"]:
        items.append({
            "date": item["date"]["S"],
            "sentiment": item["sentiment"]["S"],
            "anomaly_flag": item["anomaly_flag"]["S"],
            "overstock_risk": item["overstock_risk"]["S"],
            "latency_seconds": float(item["latency_seconds"]["S"]),
            "prompt_coverage_score": float(item["prompt_coverage_score"]["S"]),
            "model": item["model"]["S"],
            "timestamp": item["timestamp"]["S"]
        })

    items.sort(key=lambda x: x["timestamp"])

    return {
        "statusCode": 200,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(items)
    }
