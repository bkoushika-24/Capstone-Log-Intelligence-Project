import boto3
import json

dynamodb = boto3.client("dynamodb", region_name="us-east-1")
s3 = boto3.client("s3", region_name="us-east-1")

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

s3.put_object(
    Bucket="bigdata-project-bucket-24-clean",
    Key="grafana/sentiment_logs.json",
    Body=json.dumps(items, indent=2),
    ContentType="application/json"
)

print(f"Uploaded {len(items)} records to s3://bigdata-project-bucket-24-clean/grafana/sentiment_logs.json")
print(json.dumps(items, indent=2))
