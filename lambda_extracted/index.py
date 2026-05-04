import json
import time
import os
import boto3
import urllib.request
from datetime import datetime

# Clients
athena = boto3.client("athena")
s3 = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")

# CONFIG
DATABASE = "lakehouse_db"
VIEW = "v_ai_business_summary"
OUTPUT_LOCATION = "s3://bigdata-project-bucket-24-clean/athena-results/"
S3_BUCKET = "bigdata-project-bucket-24-clean"
S3_AI_PREFIX = "ai-summaries/"
HF_MODEL = "google/gemma-3-27b-it"
HF_PROVIDER = "novita"
DYNAMODB_TABLE = "query_logs"


def lambda_handler(event, context):
    print("DEBUG: Lambda started")
    start_time = time.time()

    query = f"""
    SELECT *
    FROM {DATABASE}.{VIEW}
    ORDER BY order_date DESC
    LIMIT 1
    """

    print("DEBUG: Running query:")
    print(query)

    response = athena.start_query_execution(
        QueryString=query,
        ResultConfiguration={"OutputLocation": OUTPUT_LOCATION},
    )

    query_execution_id = response["QueryExecutionId"]
    print("DEBUG: QueryExecutionId =", query_execution_id)

    wait_for_query(query_execution_id)

    row = get_query_results(query_execution_id)

    if not row:
        return {"statusCode": 404, "body": "No data found"}

    clean_payload = {
        "date": row.get("order_date"),
        "total_revenue": row.get("total_revenue"),
        "total_profit": row.get("total_profit"),
        "delay_revenue_pct": row.get("delay_revenue_pct"),
        "inventory_health_score": row.get("inventory_health_score"),
        "revenue_anomaly_flag": row.get("revenue_anomaly_flag"),
        "overstock_risk": row.get("overstock_risk"),
    }

    print("DEBUG: Clean AI payload:", clean_payload)

    prompt = f"""
You are a retail analytics AI assistant.

Daily Business Metrics:
- Date: {clean_payload['date']}
- Revenue: ${clean_payload['total_revenue']}
- Profit: ${clean_payload['total_profit']}
- Delay Revenue %: {clean_payload['delay_revenue_pct']}%
- Inventory Health Score: {clean_payload['inventory_health_score']}
- Revenue Anomaly: {clean_payload['revenue_anomaly_flag']}
- Inventory Risk: {clean_payload['overstock_risk']}

Provide:
1. Risk summary
2. Key anomaly (if any)
3. Clear business recommendation

Keep response under 200 words.
"""

    ai_analysis = invoke_huggingface(prompt)
    latency = round(time.time() - start_time, 2)

    # Sentiment / tone analysis
    sentiment, tone = analyze_sentiment(ai_analysis)
    print(f"DEBUG: Sentiment={sentiment}, Tone={tone}")

    # Evaluation metrics
    required_sections = ["risk", "anomaly", "recommendation"]
    prompt_coverage = round(
        sum(1 for s in required_sections if s.lower() in ai_analysis.lower()) / len(required_sections), 2
    )
    evaluation = {
        "latency_seconds": latency,
        "prompt_coverage_score": prompt_coverage,
        "model": HF_MODEL
    }
    print("DEBUG: Evaluation metrics:", evaluation)

    # Save full summary to S3
    summary = {
        "date": clean_payload["date"],
        "metrics": clean_payload,
        "ai_analysis": ai_analysis,
        "sentiment": sentiment,
        "tone": tone,
        "evaluation": evaluation,
        "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    }
    s3_key = f"{S3_AI_PREFIX}{clean_payload['date']}.json"
    s3.put_object(
        Bucket=S3_BUCKET,
        Key=s3_key,
        Body=json.dumps(summary, indent=2),
        ContentType="application/json"
    )
    print(f"DEBUG: AI summary saved to s3://{S3_BUCKET}/{s3_key}")

    # Log user behavior to DynamoDB
    log_query_behavior(query_execution_id, clean_payload, sentiment, evaluation)

    return {
        "statusCode": 200,
        "body": json.dumps({
            "metrics": clean_payload,
            "ai_analysis": ai_analysis,
            "sentiment": sentiment,
            "tone": tone,
            "evaluation": evaluation
        })
    }


# ===================================================
# HELPER FUNCTIONS
# ===================================================

def analyze_sentiment(text):
    positive_keywords = ["growth", "healthy", "strong", "improvement", "on track", "exceeded", "positive"]
    negative_keywords = ["anomaly", "risk", "delay", "low", "overstock", "stockout", "failed", "critical"]
    neutral_keywords = ["stable", "normal", "average", "moderate", "consistent"]

    text_lower = text.lower()
    pos = sum(1 for w in positive_keywords if w in text_lower)
    neg = sum(1 for w in negative_keywords if w in text_lower)
    neu = sum(1 for w in neutral_keywords if w in text_lower)

    if pos > neg and pos > neu:
        return "POSITIVE", "Optimistic"
    elif neg > pos and neg > neu:
        return "NEGATIVE", "Cautionary"
    else:
        return "NEUTRAL", "Informational"


def log_query_behavior(query_id, payload, sentiment, evaluation):
    try:
        table = dynamodb.Table(DYNAMODB_TABLE)
        table.put_item(Item={
            "query_id": query_id,
            "date": payload["date"],
            "sentiment": sentiment,
            "anomaly_flag": payload["revenue_anomaly_flag"],
            "overstock_risk": payload["overstock_risk"],
            "latency_seconds": str(evaluation["latency_seconds"]),
            "prompt_coverage_score": str(evaluation["prompt_coverage_score"]),
            "model": evaluation["model"],
            "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        })
        print("DEBUG: Query behavior logged to DynamoDB")
    except Exception as e:
        print(f"WARNING: DynamoDB logging failed: {e}")


def wait_for_query(query_execution_id):
    while True:
        result = athena.get_query_execution(QueryExecutionId=query_execution_id)
        status = result["QueryExecution"]["Status"]
        state = status["State"]

        print("DEBUG: Query state =", state)

        if state in ["SUCCEEDED", "FAILED", "CANCELLED"]:
            break

        time.sleep(2)

    if state == "FAILED":
        reason = status.get("StateChangeReason", "Unknown error")
        print("ATHENA ERROR:", reason)
        raise Exception(f"Athena query failed: {reason}")

    if state == "CANCELLED":
        raise Exception("Athena query was cancelled")


def get_query_results(query_execution_id):
    results = athena.get_query_results(QueryExecutionId=query_execution_id)
    rows = results["ResultSet"]["Rows"]

    if len(rows) < 2:
        return None

    headers = [col["VarCharValue"] for col in rows[0]["Data"]]
    values = [col.get("VarCharValue") for col in rows[1]["Data"]]

    return dict(zip(headers, values))


def invoke_huggingface(prompt):
    hf_token = os.environ["HF_TOKEN"]
    url = "https://router.huggingface.co/v1/chat/completions"

    payload = json.dumps({
        "model": HF_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 300,
        "temperature": 0.3,
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {hf_token}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urllib.request.urlopen(req) as response:
        result = json.loads(response.read().decode("utf-8"))
        return result["choices"][0]["message"]["content"]
