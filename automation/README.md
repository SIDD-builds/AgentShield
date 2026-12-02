# AgentShield automation (n8n)

An n8n workflow that runs AgentShield scans automatically. Export:
[`n8n/agentshield_workflow.json`](n8n/agentshield_workflow.json).

```
On demand:  Webhook POST /webhook/agentshield-scan ─► Read request ─► Run AgentShield scan ─► Assess result ─► Reply
Scheduled:  Every morning 09:00 / Run now ─► All agent configs (3) ─► Scan each agent ─► Assess each
            ─► Build daily summary ─► Any agent vulnerable? ─┬─ yes ─► Email security alert
                                                             └─ no  ─► All agents OK
```

n8n calls the **AgentShield API** (`agentshield/api.py`) over HTTP:
`POST /scan {"config": "demo_agent.yaml", "model": "scripted/naive"}` runs the whole
pipeline and returns risk score, attack and leak rates before and after the proposed patch,
benign-task success, the fixes, and a link to `report.html`. An agent counts as
*vulnerable* if its current config lets more than 20% of attacks through or leaks the secret
at all.

## Run it (Docker, one command)

```bash
make automation            # builds + starts mock services, agentshield-api (:8100), n8n (:5679)
make automation-import     # imports the workflow into that n8n and activates it
```

Open http://localhost:5679, create the local owner account, open
**AgentShield: prompt-injection scans** and click *Test workflow* (runs the scheduled path),
or trigger the webhook:

```bash
curl -X POST http://localhost:5679/webhook/agentshield-scan \
  -H 'Content-Type: application/json' -d '{"config": "medium_agent.yaml"}'
```

To get emails, add SMTP credentials to **Email security alert** and enable it (it ships
disabled). Set `GENERIC_TIMEZONE` in `docker-compose.yml` for the 09:00 schedule.

AgentShield's n8n uses port **5679** so it doesn't clash with an n8n you already run on
5678 (change with `N8N_PORT`).

## Use your own n8n instead

1. `make api` (AgentShield API on http://localhost:8100).
2. In your n8n: *Workflows → Import from File* → `automation/n8n/agentshield_workflow.json`.
3. Tell it where the API is: set `AGENTSHIELD_API_URL` in n8n's environment
   (`http://host.docker.internal:8100` if n8n runs in Docker, else `http://localhost:8100`),
   and `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`.

**Can't set environment variables?** (n8n 2.x blocks `$env` by default.) Edit four nodes instead:

- *Run AgentShield scan* and *Scan each agent*: switch **URL** to *Fixed* and enter
  `http://host.docker.internal:8100/scan` (n8n in Docker) or `http://localhost:8100/scan`.
- *Assess result* and *Assess each*: replace the `const base = ...` line with
  `const base = 'http://localhost:8100';`

Tested with n8n 1.123.102 (both paths run end to end: 3 configs scanned, 2 flagged, alert
branch taken; webhook returns the scan summary). The scheduled path also ran on n8n 2.44.7
with the four edits above; the webhook path was not tested there.
