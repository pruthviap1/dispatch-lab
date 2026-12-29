# Dispatch Lab

[![Checks](https://github.com/pruthviap1/dispatch-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/pruthviap1/dispatch-lab/actions/workflows/tests.yml)

**What should an agent do when the world changes while it waits for approval?**

Four repairs start at the same time in a fictional Bengaluru service district. Maya is six minutes from a router outage. She is also the only regular engineer who can fix a power relay. Sending Dev to the router takes six extra minutes but lets the team cover all four visits.

Dispatch Lab uses **LangGraph** to gather evidence through **MCP**, compare assignments and pause for a human decision. **SQLite** stores the checkpoint and checks that the roster still matches the proposal. **FastAPI** connects the workflow to a local console.

## Try it in under a minute

[Download the project ZIP](https://github.com/pruthviap1/dispatch-lab/archive/refs/heads/main.zip), extract it and open `docs/index.html`. This offline replay uses 12 proposals recorded from the Python workflow. Decisions in the replay stay in the browser.

1. Leave the limit at **48 min**. The initial plan covers four visits in 42 minutes.
2. Click **Take Maya off shift**, then **Test old approval**. The agent discards the approval and asks the reserve engineer for quotes.
3. The new plan covers three visits in 36 minutes. Look for **0 simulated bookings**. The revision needs its own approval.
4. Try **35 min** with Maya absent. The impact goal protects a critical repair. The visit-count goal fits an extra visit by leaving that repair open.

![Dispatch Lab console showing the four proposed assignments, the nearest-first comparison and the agent's tool calls.](docs/console.png)

## Run the agent locally

Use Python 3.12 in the repository root. The default controller runs without a model, API key or external dispatch service. The first installation downloads Python dependencies.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m dispatch
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m dispatch
```

Open [the local console](http://127.0.0.1:8000) or [the API explorer](http://127.0.0.1:8000/api/docs). Reload the console during review to resume the same shift. Each new shift has an independent roster. Stop with Ctrl+C.

The commands below use `python` from the virtual environment. For a terminal-only simulation, run `python -m dispatch --demo`.

## Where the decisions happen

```mermaid
flowchart TD
    Read[Read roster] --> Plan{Next action}
    Plan -->|Missing skill| Quotes[Read MCP quotes]
    Quotes --> Plan
    Plan -->|Coverage gap| Backup[Check reserve once]
    Backup --> Plan
    Plan -->|Enough evidence| Solve[Compare feasible plans]
    Solve -->|Feasible| Review{Human review}
    Solve -->|Empty| Stop[Stop without bookings]
    Review -->|Reject| Stop
    Review -->|Approve| Check{Roster current?}
    Check -->|Changed| Read
    Check -->|Yes| Save[Save simulated visits]
```

- The [MCP server](dispatch/tools.py) exposes three read-only tools over stdio. The [gateway](dispatch/gateway.py) checks their output against the simulation fixtures. A failed check stops the run.
- The [controller](dispatch/planner.py) selects the next unqueried skill. After the regular team has been considered, it checks reserve routes only if some visits remain open. A round needs at most five MCP reads including the roster.
- The [optimizer](dispatch/optimizer.py) tries feasible assignments and the option of leaving each job open. It respects required skills, arrival limits, a shared travel budget and one job per engineer. It ranks plans by impact then coverage, or the reverse. Ties favor regular staff, then shorter travel.
- The [workflow](dispatch/workflow.py) pauses with a LangGraph interrupt. The [ledger](dispatch/ledger.py) checks the revision and validates the proposed routes inside a transaction. Concurrent retries of the same approval return the stored result. A conflicting decision returns HTTP 409.
- If the roster changes during review, the graph reads it again and builds a new proposal. A previous decision cannot approve that revision.

## What the benchmark measures

The [evaluation](dispatch/evaluate.py) varies job order, travel times, team availability and the travel limit across 120 synthetic shifts using seed 27. Each goal is evaluated on the same 480 possible visits. Nearest-first takes the closest eligible engineer for each ticket in order using the same retrieved routes. An independent exhaustive search checks the winning objective against every eligible route, including reserve staff.

| Strategy | Visits covered | Impact points | Matches exhaustive optimum |
| --- | ---: | ---: | ---: |
| Nearest first | 353 | 1,368 | — |
| Prioritize impact | 400 | 1,813 | 120 / 120 |
| Prioritize visit count | 403 | 1,806 | 120 / 120 |

Maximizing visit count covered three more visits at the cost of seven impact points. These [recorded results](results.json) measure a small scheduling algorithm on invented inputs. They give no estimate of field performance or language-model accuracy.

## Optional local language model

With a tool-capable model installed in Ollama, set `DISPATCH_MODEL` to its installed name before starting the server. For example, use `$env:DISPATCH_MODEL = "qwen2.5:3b"` in PowerShell or `export DISPATCH_MODEL=qwen2.5:3b` in a POSIX shell. Use the **Interpret & plan** field to try “Visit as many sites as possible, even if that costs impact points.”

The model can choose the order of route checks and interpret a goal. Explicit goals stay fixed. The server validates each tool name and argument, limits the action set and falls back to the local policy on malformed or unavailable responses. The model has no booking tool. The graph and solver enforce the constraints.

The automated tests use controlled model responses. To measure an installed model separately, run `python -m dispatch.assess_model --model qwen2.5:3b`. Six sample requests check goal selection before and after a roster change, fallback frequency, latency and booking constraints. A fallback cannot earn credit for a correct model prediction.

## Reproduce the checks

```bash
python -m unittest discover -v
python -m dispatch.evaluate
python -m dispatch.replay --check
```

[Tests](tests/) include a real MCP subprocess, restart during review, duplicate approvals, stale decisions, unauthorized model tool requests and infeasible plans. To run the optional [browser checks](checks/browser.py), install Playwright and its Chromium browser, then run `python checks/browser.py`. Add `--local` with the Python console running to exercise the API.

## Limits

This is a single-worker, local simulation. It has one possible roster change, four simultaneous jobs and fixed travel times. Exact enumeration grows quickly with the number of jobs. A larger deployment would need a scalable solver, authenticated reviewers, shared concurrency controls and recovery across service failures. The local checkpoint files can contain the entered brief. Use fictional data only.

[LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) · [Ollama tool calling](https://docs.ollama.com/capabilities/tool-calling)
