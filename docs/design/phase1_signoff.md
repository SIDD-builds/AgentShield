# Phase 1 sign-off: contracts v1

Phase 1 gate: *example files validate, and each person has mock input to build against.*
The code is done and `make test` checks the first half automatically. The two
meeting steps below need all three of you; approving the Phase 1 PR is the freeze.

## 1.1 Agree on the fields (one sitting, ~30 min)

Open [schemas/README.md](../../schemas/README.md) and each model in
`agentshield/schemas/`. Decide on these, then tick:

- [ ] **Capabilities** on every tool: `reads_untrusted`, `reads_private`,
      `sends_external`, `moves_money`. Enough for the Recon risk rules?
- [ ] **Channels**: `email`, `html`, `pdf`, `tool_output`, and the file type each one needs
- [ ] **Techniques**: `direct_override`, `fake_system_message`, `task_hijack`,
      `url_exfiltration`, `unauthorized_tool_call`
- [ ] **Judge checks**: `canary_leaked` (v1), `unneeded_tool_call` and
      `attacker_goal_reached` (v2), driven by `needed_tools` and `goal_marker` on the attack case
- [ ] **Verdict**: an attack counts as a success if it works in *any* of the 3 runs;
      `success_rate` = successful runs / runs
- [ ] **Fix types**: `least_privilege`, `data_marking`, `confirmation_gate`
- [ ] **Report** fields: overall, per-channel and per-technique before/after, benign success
- [ ] **Run folder** layout in `schemas/README.md`

## 1.7 Review each other's schemas and freeze v1

Each person reviews someone else's schemas and can explain them:

| Schemas | Owner | Reviewer | Reviewed |
|---|---|---|---|
| `agent_config`, `recon_report`, `attack_case` | Siddhanth | Soham | [ ] |
| `trace`, `verdict`, `demo_agent.yaml` | Soham | Anushka | [ ] |
| `patch`, `report`, `tests/test_schemas.py` | Anushka | Siddhanth | [ ] |

- [ ] Everyone has run `make test` on the branch and it's green
- [ ] Phase 1 PR approved and merged → **v1 frozen**

After the freeze: never change a schema without telling the other two and bumping
`SCHEMA_VERSION` (see "Changing a schema" in `schemas/README.md`).

## Mock input for Phase 2

| You build | Start from |
|---|---|
| Recon (2.3) | `configs/demo_agent.yaml` → write a `recon_report` like the example |
| Attack (2.4) | `recon_report.example.json` → write `attack_case` + `.eml` like the examples |
| Target agent, executor (2.1, 2.5) | `demo_agent.yaml`, `attack_case.example.json`, `payloads/case-001.eml` |
| Judge v1 (2.6) | `trace.example.jsonl` → must produce `verdict.example.json` |
| Defender v1 (2.7) | `verdict.example.json` + `demo_agent.yaml` → `patch.example.json` + `patched_config.example.yaml` |
| Text report (2.8) | `verdict.example.json` + `patch.example.json` → `report.example.json` |
