"""A real MCP stdio server. No arbitrary SQL tool is exposed."""
import os
import re
import psycopg
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("deskpilot-employee-data")

@mcp.tool()
def get_leave_balance(employee_id: str) -> dict:
    """Retrieve the authenticated employee's leave balance from PostgreSQL."""
    principal = os.environ.get("DESKPILOT_AUTH_EMPLOYEE", "")
    if not re.fullmatch(r"E\d{3}", employee_id) or employee_id != principal:
        return {"status": "forbidden"}
    with psycopg.connect(os.environ["MCP_DATABASE_URL"], connect_timeout=5) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """SELECT annual_entitlement, annual_used, sick_entitlement, sick_used, balance_as_of
                FROM employee_leave WHERE employee_id = %s""",
                (employee_id,),
            )
            record = cursor.fetchone()
    if record is None:
        return {"status": "not_found"}
    annual, used, sick, sick_used, as_of = record
    return {"status": "ok", "annual_remaining": annual - used,
            "sick_remaining": sick - sick_used, "as_of": as_of.isoformat()}

if __name__ == "__main__":
    mcp.run(transport="stdio")
