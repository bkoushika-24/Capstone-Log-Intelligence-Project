import json
import urllib.request

GRAFANA_URL = "https://g-a722828148.grafana-workspace.us-east-1.amazonaws.com"
import os
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SENTIMENT_URL = "https://zjvajdori3.execute-api.us-east-1.amazonaws.com/prod/sentiment"

dashboard = {
    "dashboard": {
        "id": 1,
        "uid": "efj71lo3obnk0e",
        "title": "Retail AI Analytics Dashboard",
        "schemaVersion": 36,
        "version": 6,
        "refresh": "5m",
        "panels": [
            {
                "id": 1, "title": "Revenue Over Time", "type": "timeseries",
                "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
                "datasource": {"type": "grafana-athena-datasource", "uid": "cfj71kklntclcb"},
                "targets": [{"refId": "A", "format": 0,
                    "rawSQL": "SELECT date_parse(order_date, '%Y-%m-%d') AS time, CAST(total_revenue AS DOUBLE) AS revenue FROM lakehouse_db.v_ai_business_summary ORDER BY order_date ASC",
                    "connectionArgs": {"catalog": "AwsDataCatalog", "database": "lakehouse_db", "region": "us-east-1", "resultReuseEnabled": False}}]
            },
            {
                "id": 2, "title": "Profit Over Time", "type": "timeseries",
                "gridPos": {"x": 12, "y": 0, "w": 12, "h": 8},
                "datasource": {"type": "grafana-athena-datasource", "uid": "cfj71kklntclcb"},
                "targets": [{"refId": "A", "format": 0,
                    "rawSQL": "SELECT date_parse(order_date, '%Y-%m-%d') AS time, CAST(total_profit AS DOUBLE) AS profit FROM lakehouse_db.v_ai_business_summary ORDER BY order_date ASC",
                    "connectionArgs": {"catalog": "AwsDataCatalog", "database": "lakehouse_db", "region": "us-east-1", "resultReuseEnabled": False}}]
            },
            {
                "id": 3, "title": "Inventory Health Score", "type": "gauge",
                "gridPos": {"x": 0, "y": 8, "w": 6, "h": 8},
                "options": {"minValue": 0, "maxValue": 100},
                "datasource": {"type": "grafana-athena-datasource", "uid": "cfj71kklntclcb"},
                "targets": [{"refId": "A", "format": 1,
                    "rawSQL": "SELECT CAST(inventory_health_score AS DOUBLE) AS inventory_health_score FROM lakehouse_db.v_ai_business_summary ORDER BY order_date DESC LIMIT 1",
                    "connectionArgs": {"catalog": "AwsDataCatalog", "database": "lakehouse_db", "region": "us-east-1", "resultReuseEnabled": False}}]
            },
            {
                "id": 4, "title": "Delay Revenue %", "type": "timeseries",
                "gridPos": {"x": 6, "y": 8, "w": 12, "h": 8},
                "datasource": {"type": "grafana-athena-datasource", "uid": "cfj71kklntclcb"},
                "targets": [{"refId": "A", "format": 0,
                    "rawSQL": "SELECT date_parse(order_date, '%Y-%m-%d') AS time, CAST(delay_revenue_pct AS DOUBLE) AS delay_revenue_pct FROM lakehouse_db.v_ai_business_summary ORDER BY order_date ASC",
                    "connectionArgs": {"catalog": "AwsDataCatalog", "database": "lakehouse_db", "region": "us-east-1", "resultReuseEnabled": False}}]
            },
            {
                "id": 5, "title": "Revenue Anomaly Flags", "type": "table",
                "gridPos": {"x": 18, "y": 8, "w": 6, "h": 8},
                "datasource": {"type": "grafana-athena-datasource", "uid": "cfj71kklntclcb"},
                "targets": [{"refId": "A", "format": 1,
                    "rawSQL": "SELECT order_date, revenue_anomaly_flag, overstock_risk, CAST(total_revenue AS DOUBLE) AS total_revenue FROM lakehouse_db.v_ai_business_summary ORDER BY order_date DESC LIMIT 10",
                    "connectionArgs": {"catalog": "AwsDataCatalog", "database": "lakehouse_db", "region": "us-east-1", "resultReuseEnabled": False}}]
            },
            {
                "id": 6, "title": "AI Sentiment & Evaluation Metrics", "type": "table",
                "gridPos": {"x": 0, "y": 16, "w": 24, "h": 8},
                "datasource": {"type": "yesoreyeram-infinity-datasource", "uid": "afj7aeeiitvr4b"},
                "targets": [{
                    "refId": "A",
                    "type": "json",
                    "source": "url",
                    "url": SENTIMENT_URL,
                    "format": "table",
                    "root_selector": "",
                    "json_options": {"root_is_not_array": False, "columnar": False},
                    "columns": [
                        {"selector": "date", "text": "Date", "type": "string"},
                        {"selector": "sentiment", "text": "Sentiment", "type": "string"},
                        {"selector": "anomaly_flag", "text": "Anomaly Flag", "type": "string"},
                        {"selector": "latency_seconds", "text": "Latency (s)", "type": "number"},
                        {"selector": "prompt_coverage_score", "text": "Coverage Score", "type": "number"},
                        {"selector": "model", "text": "Model", "type": "string"},
                        {"selector": "timestamp", "text": "Timestamp", "type": "string"}
                    ]
                }]
            }
        ]
    },
    "overwrite": True,
    "folderId": 0
}

payload = json.dumps(dashboard).encode("utf-8")
req = urllib.request.Request(
    f"{GRAFANA_URL}/api/dashboards/db",
    data=payload,
    headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
    method="POST"
)
with urllib.request.urlopen(req) as resp:
    result = json.loads(resp.read())
    print("Dashboard updated:", result)
