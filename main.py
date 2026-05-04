from fastapi import FastAPI
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from multi_agent import build_graph
import boto3
import json

app = FastAPI(title="Retail AI Multi-Agent API")
dynamodb = boto3.client("dynamodb", region_name="us-east-1")


class QueryRequest(BaseModel):
    query: str = "Run daily retail analytics pipeline"


# ── POST /run-pipeline ────────────────────────────────────────
# Runs all 3 agents and returns the full report
@app.post("/run-pipeline")
def run_pipeline(request: QueryRequest):
    graph = build_graph()
    result = graph.invoke({
        "messages": [HumanMessage(content=request.query)],
        "business_summary": "",
        "research_insights": "",
        "sentiment": "",
        "final_report": ""
    })
    return {
        "business_summary": result["business_summary"],
        "research_insights": result["research_insights"][:300],
        "sentiment": result["sentiment"],
        "final_report": result["final_report"]
    }


# ── GET /sentiment-logs ───────────────────────────────────────
# Returns DynamoDB query logs
@app.get("/sentiment-logs")
def get_sentiment_logs():
    response = dynamodb.scan(TableName="query_logs")
    items = []
    for item in response["Items"]:
        items.append({
            "date": item["date"]["S"],
            "sentiment": item["sentiment"]["S"],
            "anomaly_flag": item["anomaly_flag"]["S"],
            "latency_seconds": item["latency_seconds"]["S"],
            "prompt_coverage_score": item["prompt_coverage_score"]["S"],
            "model": item["model"]["S"],
            "timestamp": item["timestamp"]["S"]
        })
    return {"logs": items, "count": len(items)}


# ── GET /health ───────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "agents": ["business_agent", "research_agent", "synthesis_agent"]}
