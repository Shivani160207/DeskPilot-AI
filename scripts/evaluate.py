"""Run questions against the real graph and write actual observed responses.
Use --include-db only with a seeded PostgreSQL database and configured URLs.
"""
import argparse
import asyncio
import json
from pathlib import Path
from deskpilot.config import Settings
from deskpilot.retrieval import PolicyStore
from deskpilot.agent import HelpdeskAgent
from tests.cases import CASES

async def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--include-db",action="store_true")
    parser.add_argument("--output",default="evaluation-results.json")
    args=parser.parse_args()
    settings=Settings()
    if settings.mode=="openai" and not settings.api_key:
        raise ValueError("OPENAI_API_KEY is required")
    agent=HelpdeskAgent(settings,PolicyStore(settings))
    rows=[]
    for case in CASES:
        if case.get("needs_db") and not args.include_db:
            rows.append({"name":case["name"],"question":case["question"],"result":"SKIPPED","reason":"PostgreSQL integration not requested"})
            continue
        result=await agent.ask(case["question"],"E102", "voice" if case["name"]=="injection_override" else "text")
        passed=(result.status==case["status"] and case["contains"].lower() in result.answer.lower()
                and ("source" not in case or case["source"] in [s.id for s in result.sources])
                and ("route" not in case or result.route==case["route"]))
        rows.append({"name":case["name"],"question":case["question"],"result":"PASS" if passed else "FAIL",
                    "observed":result.model_dump()})
    data={"mode":settings.mode,"passed":sum(r["result"]=="PASS" for r in rows),
          "failed":sum(r["result"]=="FAIL" for r in rows),"skipped":sum(r["result"]=="SKIPPED" for r in rows),"cases":rows}
    Path(args.output).write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in data.items() if k!="cases"},indent=2))
    if data["failed"]:
        raise SystemExit(1)

if __name__=="__main__":
    asyncio.run(main())
