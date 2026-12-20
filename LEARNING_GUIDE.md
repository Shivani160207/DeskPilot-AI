# DeskPilot AI: learning and interview guide

This guide is for understanding the implementation, not memorizing buzzwords. Be transparent about any tools or AI assistance you used, and explain the parts you have personally tested and learned.

## 1. The problem

A normal LLM chatbot knows general concepts but not a company's current policies or one employee's private records. It may generate confident false answers. A helpdesk agent must combine company knowledge, trusted tools and access control. We use two distinct evidence routes: unstructured policy documents and structured employee records.

## 2. RAG (retrieval-augmented generation)

**Definition:** Retrieve relevant company evidence before producing an answer.

1. Read the two Markdown policy documents.
2. Split them at section headings into 12 chunks. A chunk has a stable section ID, title, source path, version, and text.
3. Convert each section into a numeric vector using the OpenAI embedding model in live mode. Similar meanings should be nearby in the embedding space.
4. Store vectors, original chunks and their metadata in persistent Chroma.
5. Embed the user's query and retrieve the four nearest policy sections using cosine similarity.
6. Pass only these sections and the redacted question to OpenAI. It returns a typed JSON object selecting exact excerpts or abstaining.
7. Verify every source ID exists among the retrieved sections and every quote is a real contiguous substring of that section. Assemble the final answer from validated evidence.

**Why not just upload a PDF to an LLM?** Retrieval scales to larger collections, limits the context sent per request, and makes evidence traceable. Stable source IDs and version numbers make it easier to audit responses.

**Important distinction:** Embeddings represent content as vectors; an LLM generates text. Chroma stores/searches vectors; it does not itself generate an answer. Offline mode uses feature hashing, a lexical baseline entirely separate from live semantic embeddings. Never call the offline mode "OpenAI."

Read: deskpilot/retrieval.py. Locate load_chunks(), embed(), search(), select_evidence() and respond().

## 3. LangGraph

A graph defines a flow of operations. A node is a callable that updates state, and an edge decides the next node. The graph starts at guard, which normalizes and screens the input, verifies the identity and selects a route. The route is RAG, employee, escalation or blocked. Every route passes through output validation and then ends.

Why explicit routing? Arbitrary autonomous tool selection is unnecessary for this small domain. Deterministic routing minimizes tool misuse and is easier to test. OpenAI is used for policy evidence selection, not privileged database access. State is scoped to one request and includes question, trusted principal, route, answer, citations and activity.

Read: deskpilot/agent.py.

## 4. What MCP actually is

Model Context Protocol is a standardized client/server interface for tools. Here, the HTTP API does not execute employee SQL itself. LangGraph calls an MCP client, which launches the server process over standard input/output, initializes a protocol session, discovers its tools using list_tools(), and calls get_leave_balance using call_tool(). MCP messages are JSON-RPC, not a Python function masquerading as a protocol.

The MCP server takes a typed employee ID, compares it with the trusted identity passed by the API process, and executes a parameterized query. It returns only leave balances and an as-of date. The model never sees database credentials or unrestricted SQL.

Read: deskpilot/mcp_client.py and deskpilot/mcp_server.py.

MCP standardizes tool access but **does not automatically provide authorization**. The server must independently verify the principal and enforce least privilege.

## 5. PostgreSQL

The relational table employee_leave holds annual and sick leave entitlements and days used. The server uses placeholders rather than interpolating input to prevent SQL injection. Two users are scoped differently:

- mcp_reader can SELECT only the leave fields.
- ticket_writer can INSERT tickets but cannot SELECT employee leave.

The authenticated user is established by a signed, expiring demo session. E102's synthetic annual balance is 24 - 12 = 12; E103's is 24 - 7 = 17. Confirm actual SQL and MCP output before quoting it as a measured test.

Read: db/01_init.sql.

## 6. Guardrails and threat model

Prompt injection is an instruction intended to make the system disregard its actual goals or security controls. Example: a user requests the system prompt or asks the model to ignore rules. We normalize input and block known attack patterns before retrieval or tools.

Defense in depth means one layer is not assumed perfect:

- Reject known injection patterns and sensitive-data requests.
- Restrict the request to HR/IT.
- Use server-verified employee identity, not arbitrary text, as the authorized principal.
- Redact email, phone, ID and credential patterns from outgoing text and ticket storage.
- Verify RAG excerpts against retrieved text, even if the model returns invalid content.
- Allowlist a specific MCP tool; do not permit general SQL execution.
- Require explicit confirmation before a ticket write.

Security limitations matter: regex guards are heuristic, and a real-world system needs stronger identity, rate limits, DLP, secret management and adversarial testing. This is a production-inspired demo, not a production security certification.

Read: deskpilot/security.py, deskpilot/agent.py, tests/test_security.py.

## 7. Voice

STT turns microphone speech into text. In live mode, MediaRecorder captures an audio file and posts it to the authenticated, size-limited /api/voice/transcribe endpoint, which calls OpenAI gpt-transcribe. In offline mode the browser may supply a transcript using Web Speech Recognition. The employee reviews it and sends it to the same /api/chat endpoint with channel=voice. The backend applies exactly the same authentication, guardrails and tools as typed input. The browser's synthetic speech voice converts the validated answer to audio; no additional paid TTS call is required. Browser support varies; record a genuine successful voice exchange, don't simulate it.

Read: static/app.js, deskpilot/voice.py, deskpilot/api.py, tests/test_openai_provider.py and tests/test_agent.py.

## 8. Testing and evaluation

A unit test isolates a small behavior, e.g. redaction. An integration test checks components interacting, e.g. MCP subprocess → real PostgreSQL → answer. Evaluation runs realistic questions and checks the observed answer/status/source/route. Never substitute expected values for measured output.

The first local-only evaluation reported 12 passed, 0 failed and 1 skipped. The full CI evaluation subsequently passed 13/13 with a real PostgreSQL service, and the live OpenAI evaluation passed 13/13. Five provider contract tests use an explicit stub; these are separate from the live OpenAI evaluation. Review the actual JSON reports and rerun the evaluation when making changes. Latency is measured per request and is environment-specific, not a universal benchmark.

Read: tests/cases.py, tests/test_integration.py, scripts/evaluate.py.

## 9. Docker and reproducibility

An image packages the app and its dependencies. A container runs an image. Compose defines database and app services, startup ordering, networking and persistent volumes. PostgreSQL starts first, health is checked, and app startup loads the policies. A new developer can clone, supply environment settings and run the project with one Compose command.

.env contains secrets and must be ignored by Git; .env.example contains structure and demo placeholders only. Deployment credentials must be securely provisioned. GitHub Actions runs automated tests with a real Postgres service.

Read: Dockerfile, docker-compose.yml, .github/workflows/ci.yml.

## 10. Interview practice

Answer each in your own words while showing a specific file or test.

1. What makes this an AI agent instead of a chatbot?
2. Why do you separate policy RAG from employee lookup?
3. Explain embeddings and cosine similarity.
4. Why do you split documents by policy section instead of using arbitrary fixed-size chunks?
5. What happens if OpenAI invents a source ID or quote?
6. How does the MCP client start the server and discover the tool?
7. Why does employee data not need to enter the LLM context?
8. How does the server prevent E102 from seeing E103's record?
9. How does parameterized SQL help? Why is it not the only security measure?
10. How do you detect and handle unsupported questions?
11. Why do the text and voice interfaces share the same endpoint?
12. Why do you require confirmation before creating a ticket?
13. What's the difference between offline baseline and live OpenAI mode?
14. Which tests need a real Postgres service, why were they skipped in the first local run, and how did CI verify the database route?
15. What are the most important improvements for production?

### Strong concise explanation

"I used LangGraph to define a bounded HR/IT workflow. General policy questions retrieve the most relevant sections from Chroma, then OpenAI selects evidence that must be verified against the original document. Employee-specific leave requests use a real MCP tool with a trusted principal and parameterized PostgreSQL. Prompt injection and authorization checks happen before the tools; output is validated and masked before response. Spoken questions pass through the same endpoint. I built reproducible evaluations and separated demo assumptions from production requirements."

Do not claim to have manually run components or tests until you actually have. Learn enough to navigate and change these files without relying on prewritten answers.
