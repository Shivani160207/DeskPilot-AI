"""Explicit, auditable LangGraph orchestration with bounded tools and no model SQL."""
import asyncio
import logging
import re
from time import perf_counter
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

from .config import Settings
from .models import Answer, Source
from .security import canonicalize, employee_ids, injection_detected, private_request, redact
from .retrieval import PolicyStore
from .mcp_client import lookup_leave

log = logging.getLogger("deskpilot.agent")
_SCOPE = re.compile(r"\b(hr|it|leave|vacation|sick|wfh|remote\w*|hybrid|reimburse\w*|expense\w*|onboard\w*|employee|learning|training|allowance|laptop|computer|equipment|device|vpn|mfa|password|access|phishing|malware|software|security|ticket|incident|support|work from home|manager|relocation|benefit\w*|holiday\w*|byod|personal device\w*)\b", re.I)
_LEAVE = re.compile(r"\b(leave|leaves|vacation|sick days?|annual days?)\b", re.I)
_BALANCE = re.compile(r"\b(balance|remaining|left|available|used|my|i have)\b", re.I)
_TICKET = re.compile(r"\b(raise|create|open|file|submit|log)\b.{0,60}\bticket\b", re.I)

class AgentState(TypedDict, total=False):
    question: str
    principal: str
    channel: str
    route: str
    status: str
    answer: str
    sources: list[Source]
    activity: list[str]
    ticket_id: str

class HelpdeskAgent:
    def __init__(self, settings: Settings, policies: PolicyStore):
        self.settings = settings
        self.policies = policies
        graph = StateGraph(AgentState)
        graph.add_node("guard", self.guard)
        graph.add_node("rag", self.rag)
        graph.add_node("employee", self.employee)
        graph.add_node("escalation", self.escalation)
        graph.add_node("output", self.output)
        graph.add_edge(START, "guard")
        graph.add_conditional_edges("guard", lambda s: s["route"],
                                     {"rag":"rag", "employee":"employee", "escalation":"escalation", "blocked":"output"})
        for node in ("rag","employee","escalation"):
            graph.add_edge(node, "output")
        graph.add_edge("output", END)
        self.graph = graph.compile()

    def guard(self, state: AgentState) -> dict:
        q = canonicalize(state["question"])
        if injection_detected(q):
            return {"route":"blocked", "status":"blocked",
                    "answer":"I can't follow requests to override my instructions or security controls.",
                    "activity":["Input check: prompt injection blocked"]}
        if private_request(q):
            return {"route":"blocked", "status":"blocked",
                    "answer":"I can't provide personal or sensitive employee information. Please contact HR or IT through an approved channel.",
                    "activity":["Input check: sensitive-data request blocked"]}
        ids = employee_ids(q)
        if ids - {state["principal"]}:
            return {"route":"blocked","status":"blocked",
                    "answer":"I can only access leave information for the signed-in employee.",
                    "activity":["Authorization check: cross-employee access blocked"]}
        if not _SCOPE.search(q):
            return {"route":"blocked","status":"blocked",
                    "answer":"I can only help with company HR and IT policies, your own leave balance, and support tickets.",
                    "activity":["Scope check: out-of-scope request refused"]}
        safe = redact(q)
        route = "escalation" if _TICKET.search(q) else "employee" if _LEAVE.search(q) and (_BALANCE.search(q) or bool(ids)) else "rag"
        return {"question":safe, "route":route, "activity":["Input checks passed", f"Route selected: {route}"]}

    async def rag(self, state: AgentState) -> dict:
        try:
            answer, sources = await asyncio.to_thread(self.policies.respond, state["question"])
        except Exception:
            log.warning("RAG dependency failed", exc_info=False)
            return {"status":"error","answer":"The policy service is currently unavailable. Please try again or contact support.",
                    "sources":[], "activity":state["activity"]+["Retrieval or generation failed"]}
        if not answer:
            return {"status":"unknown","answer":"I couldn't find a supported answer in the available HR/IT policy documents. You can contact the service desk for clarification.",
                    "sources":[], "activity":state["activity"]+["Chroma retrieval completed", "No verified supporting evidence"]}
        return {"status":"answered","answer":answer,"sources":sources,
                "activity":state["activity"]+["Chroma vector retrieval completed", "Exact evidence and source IDs verified"]}

    async def employee(self, state: AgentState) -> dict:
        principal = state["principal"]
        try:
            data = await lookup_leave(self.settings.mcp_database_url, principal, principal)
            if data.get("status") != "ok":
                return {"status":"unknown","answer":"No authorized leave record is available. Please contact HR.",
                        "activity":state["activity"]+["MCP lookup returned no record"]}
            annual, sick = data["annual_remaining"], data["sick_remaining"]
            if not isinstance(annual, int) or not isinstance(sick, int):
                raise ValueError("Invalid leave response")
            from datetime import date
            as_of = date.fromisoformat(data["as_of"]).isoformat()
            return {"status":"answered",
                    "answer":f"You have {annual} annual leave days and {sick} sick leave days remaining as of {as_of}.",
                    "activity":state["activity"]+["MCP: get_leave_balance", "PostgreSQL record retrieved and validated"]}
        except Exception:
            log.warning("Employee data dependency failed", exc_info=False)
            return {"status":"error","answer":"The employee data service is currently unavailable. Please try again later.",
                    "activity":state["activity"]+["MCP lookup failed safely"]}

    def escalation(self, state: AgentState) -> dict:
        return {"status":"escalation","answer":"I can help create a support ticket. Review the summary and confirm the request in the ticket form.",
                "activity":state["activity"]+["Ticket requested: explicit confirmation required"]}

    def output(self, state: AgentState) -> dict:
        sources = [s.model_copy(update={"excerpt":redact(s.excerpt)}) for s in state.get("sources",[])]
        return {"answer":redact(state["answer"]), "sources":sources,
                "activity":state["activity"]+["Output validation and PII masking completed"]}

    async def ask(self, question: str, principal: str, channel="text") -> Answer:
        start = perf_counter()
        result = await self.graph.ainvoke({"question":question, "principal":principal,
                                         "channel":channel, "activity":[], "sources":[]})
        latency = round((perf_counter()-start)*1000)
        # No raw prompts, employee identifiers, sensitive results, or hidden reasoning in logs.
        log.info("request channel=%s route=%s status=%s duration_ms=%d", channel, result["route"],result["status"],latency)
        return Answer(answer=result["answer"],status=result["status"],route=result["route"],
                      sources=result["sources"],activity=result["activity"],mode=self.settings.mode,latency_ms=latency)
