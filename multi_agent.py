import os
import json
import boto3
import urllib.request
from typing import TypedDict, List, Annotated
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_community.tools import ArxivQueryRun, WikipediaQueryRun
from langchain_community.utilities import ArxivAPIWrapper, WikipediaAPIWrapper
import operator

# ── AWS clients ──────────────────────────────────────────────
lambda_client = boto3.client("lambda", region_name="us-east-1")
dynamodb = boto3.client("dynamodb", region_name="us-east-1")

# ── HuggingFace config ───────────────────────────────────────
import os
hf_token = os.getenv("HUGGINGFACE_TOKEN")
HF_MODEL = "google/gemma-3-27b-it"

# ── Tools ────────────────────────────────────────────────────
arxiv_tool = ArxivQueryRun(api_wrapper=ArxivAPIWrapper(top_k_results=2))
wiki_tool = WikipediaQueryRun(api_wrapper=WikipediaAPIWrapper(top_k_results=1))


# ── Shared State ─────────────────────────────────────────────
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]
    business_summary: str
    research_insights: str
    sentiment: str
    final_report: str


# ── HuggingFace LLM call ─────────────────────────────────────
def call_hf(prompt: str) -> str:
    payload = json.dumps({
        "model": HF_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 300,
        "temperature": 0.3,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://router.huggingface.co/v1/chat/completions",
        data=payload,
        headers={"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
        return result["choices"][0]["message"]["content"]


# ── Agent 1: Business Analyst ─────────────────────────────────
# Calls your existing AWS Lambda to get AI business summary
def business_agent(state: AgentState) -> AgentState:
    print(">> Agent 1: Business Analyst running...")
    response = lambda_client.invoke(
        FunctionName="business-summary-lambda",
        InvocationType="RequestResponse"
    )
    result = json.loads(response["Payload"].read())
    body = json.loads(result["body"])

    summary = (
        f"Date: {body['metrics']['date']}\n"
        f"Revenue: ${body['metrics']['total_revenue']}\n"
        f"Profit: ${body['metrics']['total_profit']}\n"
        f"Anomaly: {body['metrics']['revenue_anomaly_flag']}\n"
        f"Overstock Risk: {body['metrics']['overstock_risk']}\n"
        f"AI Analysis: {body['ai_analysis']}\n"
        f"Sentiment: {body['sentiment']}"
    )

    return {
        "messages": [AIMessage(content=f"[Business Agent] {summary}")],
        "business_summary": summary,
        "research_insights": state.get("research_insights", ""),
        "sentiment": body["sentiment"],
        "final_report": state.get("final_report", "")
    }


# ── Agent 2: Research Agent ───────────────────────────────────
# Searches Arxiv + Wikipedia based on anomaly from Agent 1
def research_agent(state: AgentState) -> AgentState:
    print(">> Agent 2: Research Agent running...")
    anomaly = "retail revenue anomaly detection supply chain"

    arxiv_results = arxiv_tool.run(anomaly)
    wiki_results = wiki_tool.run("supply chain anomaly detection")

    insights = f"Arxiv: {arxiv_results[:500]}\nWikipedia: {wiki_results[:300]}"

    return {
        "messages": [AIMessage(content=f"[Research Agent] {insights}")],
        "business_summary": state["business_summary"],
        "research_insights": insights,
        "sentiment": state["sentiment"],
        "final_report": state.get("final_report", "")
    }


# ── Agent 3: Report Synthesizer ───────────────────────────────
# Combines business summary + research insights into final report
def synthesis_agent(state: AgentState) -> AgentState:
    print(">> Agent 3: Synthesis Agent running...")

    prompt = f"""
You are a senior retail analytics consultant.

Business Summary:
{state['business_summary']}

Research Context:
{state['research_insights']}

Sentiment: {state['sentiment']}

Generate a concise executive report with:
1. Situation summary
2. Research-backed recommendations
3. Risk mitigation steps

Keep under 200 words.
"""
    report = call_hf(prompt)

    return {
        "messages": [AIMessage(content=f"[Synthesis Agent] {report}")],
        "business_summary": state["business_summary"],
        "research_insights": state["research_insights"],
        "sentiment": state["sentiment"],
        "final_report": report
    }


# ── Build LangGraph ───────────────────────────────────────────
def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("business_agent", business_agent)
    graph.add_node("research_agent", research_agent)
    graph.add_node("synthesis_agent", synthesis_agent)

    graph.set_entry_point("business_agent")
    graph.add_edge("business_agent", "research_agent")
    graph.add_edge("research_agent", "synthesis_agent")
    graph.add_edge("synthesis_agent", END)

    return graph.compile()


# ── Run directly ──────────────────────────────────────────────
if __name__ == "__main__":
    graph = build_graph()
    result = graph.invoke({
        "messages": [HumanMessage(content="Run daily retail analytics pipeline")],
        "business_summary": "",
        "research_insights": "",
        "sentiment": "",
        "final_report": ""
    })
    print("\n========== FINAL REPORT ==========")
    print(result["final_report"])
    print("==================================")
