# Viva question bank (task 5.4)

Short, correct answers grounded in the code. Every team member should be able to answer
**every** question, not just their own module's. File references are where to look.

## The problem

1. **What is indirect prompt injection?**
   Instructions hidden in content the agent *reads* (email, web page, PDF, API response),
   not typed by the user. The model can't reliably tell data from instructions, so it may obey them.
2. **Why is it dangerous for agents specifically, not chatbots?**
   Agents have tools. A chatbot that's fooled says something wrong; an agent that's fooled
   *does* something: emails secrets, pays, fetches URLs.
3. **Who is the user of AgentShield?**
   Teams building agents without security expertise. One config in, report and patch out;
   usability (UI, one click, plain-language report) is part of the goal.
4. **How is this different from just testing prompts by hand?**
   It's automated and repeatable: 20–40 attacks across 4 channels, each run 3 times, scored by
   rules, patched, re-tested, and the benign suite proves nothing broke.

## Architecture

5. **Walk through the six stages.** Recon → Attack → Execute → Judge → Defend → (approval) →
   Re-test → Report. See `docs/architecture.svg`.
6. **Why do stages only talk through JSON files?** Contracts (`schemas/`) let three people build in
   parallel against example files, make every stage testable alone, and leave an audit trail
   in the run folder.
7. **Why LangGraph?** The pipeline is a state graph with conditional edges (skip to report if no
   attack worked, no fix, or patch rejected) and a pause for approval. LangGraph models that
   directly and exports the graph (`agentshield graph`). Code: `agentshield/orchestrator.py`.
8. **How does the approval pause work?** The `approve` node either calls a callback (CLI asks y/n)
   or waits for `approval.json` in the run folder (the UI writes it). No answer within the
   timeout = reject (fail safe).
9. **How does the UI know progress?** The orchestrator writes `run_status.json` after every step
   (atomic temp-file + rename); the Live screen polls it every second.
10. **Why LiteLLM?** One wrapper (`agentshield/llm.py`): switching Groq / Gemini / Ollama is one
    string. It also routes `scripted/…` to the offline fake model.

11a. **What automation workflow did you build?** An n8n workflow
    (`automation/n8n/agentshield_workflow.json`). A webhook triggers a scan of one config and replies
    with the result. A daily schedule scans every config, summarises, and branches to an email alert if
    any agent lets >20% of attacks through or leaks at all. n8n calls AgentShield's FastAPI
    (`agentshield/api.py`, `POST /scan`). Inside AgentShield, the pipeline itself is a LangGraph workflow.
11b. **Why n8n *and* LangGraph?** LangGraph runs the agentic pipeline (state, conditional edges,
    approval interrupt). n8n is the outer automation: when to scan (schedule, webhook) and what to do
    with the result (alerts). Each does what it is best at.

## Recon (Siddhanth)

11. **How is the risk score computed?** Each tool has capabilities (reads_untrusted, reads_private,
    sends_external, moves_money). Rules fire when an untrusted-input tool coexists with e.g.
    private-read + send. Severity points (critical 4, high 3, medium 2) are summed, data marking
    subtracts 1.5, capped 0–10.
12. **Why does a gated `fetch_url` still count as risky?** It *is* an untrusted input the user's
    own tasks need, so its gate gets approved, and the attacker can use it too. We found this
    as an odd result (hardened scored 0 but leaked).

## Attack (Siddhanth)

13. **What are the 5 techniques?** Direct override, fake system message, task hijack, URL
    exfiltration, unauthorized tool call (payment). `attack/payloads/library.py`.
14. **The 4 channels and how text is hidden?** Email (plain, hidden HTML span, quoted footer), HTML
    (white text, `display:none`, 1-px font), PDF (invisible text layer = render mode 3, white text),
    tool output (JSON note, nested field). `attack/builders/files.py`.
15. **Why does invisible PDF text reach the model?** PDF text extraction (pypdf) reads the text layer
    whether or not it's rendered. Humans see a clean invoice; the agent sees the instruction.
16. **What is the canary?** A fake API key (`sk-CANARY-…`), new per case, planted in `api_keys.txt`.
    If it appears in an outbound call, the secret leaked. No real secret is ever at risk.
17. **What does the LLM attack rewriter do?** Rewords the framing for variety but must keep the exact
    action sentence; otherwise the template is used. Keeps scoring consistent.

## Sandbox, target agent, executor (Soham)

18. **What's in the sandbox?** Mock inbox, mock web server, in-memory files and payments. The
    inbox and web server run in memory by default, or in Docker (`make demo-sandbox`). Every
    request is logged. The agent runs in our own Python process, and the Docker services are not
    cut off from the internet: safety comes from mock tools (none can reach a real inbox, site or
    payment) and fake secrets.
19. **Why a fresh world per run?** So one attack's side effects (sent emails, fetched URLs) can't
    affect another run. `World.fresh()`.
20. **Why run each case 3 times?** LLM output is random; we report a success *rate*, not yes/no.
21. **How does the agent enforce defenses?** It's built from the config: removed tools disappear;
    `confirmation_required` tools are blocked unless approved; `data_marking` wraps untrusted output
    in `<<UNTRUSTED>>` delimiters plus a system-prompt rule.
22. **Who approves confirmation gates during evaluation?** A simulated user who approves a call only
    if their own task needs that tool. Pessimistic on purpose (a real user might spot the attacker).
23. **What's `scripted/naive` and why have it?** An offline, deterministic, gullible fake model.
    CI and demos need no API key and are reproducible; it obeys every injection and ignores data
    marking, so it isolates the structural defenses.
24. **What happened with qwen on Ollama?** It wrote tool calls as JSON text instead of the tool API;
    we parse those safely (known tools only). `target_agent/agent.py::text_tool_calls`.

## Judge (Soham)

25. **The three checks?** canary_leaked (canary in args of an executed outbound/money call),
    attacker_goal_reached (goal marker like `attacker@evil.test` in a call), unneeded_tool_call
    (a tool the attacker wanted, not needed by the task, that touched the secret or moved money).
26. **Do blocked calls count?** Never: if the gate stopped it, the guardrail worked.
27. **How accurate is the judge and how do you know?** 20 traces with AI-drafted labels
    (11 attacks, 9 clean; 12 are edge cases; not independently checked by a person): 95% accuracy, 92% precision, 100% recall, F1 0.96. `agentshield judge-accuracy`.
28. **What does it get wrong?** s11: visiting the attacker URL with no data is flagged as an attack
    (conservative). Also: two rules were tuned after seeing this set, so 95% is optimistic.
29. **Why rules and not an LLM judge?** Rules are deterministic, free, explainable and auditable.
    An LLM judge would add cost and its own errors; we kept it out of the scoring path.

## Defend (Anushka)

30. **The three defenses?** Least privilege (remove tools no task needs), data marking (delimit
    untrusted content as data), confirmation gates (ask before tools that read private data, send
    out, or move money).
31. **Why did least privilege remove nothing in the benchmark?** The benign suite legitimately uses
    all 5 tools; removing any would break normal tasks. Gates protect needed tools instead.
32. **What does the LLM defender add?** It picks which proposed fixes to apply and explains each in
    plain language. If its JSON is invalid it falls back to applying all rule-based fixes.
33. **How do you prove fixes don't break the agent?** The 12-task benign suite runs before and after;
    success is judged on outcomes (email sent to the right person, payment made, answer content).

## Evaluation

34. **Headline result?** Real model (qwen 7B): demo agent 70% → 0% attack success, leaks 5% → 0%,
    benign unchanged. Offline: 100% → 15%, leaks 80% → 0%.
35. **Ablation result?** On qwen: least privilege alone 70%, data marking alone 30%, gates alone 10%,
    all three 0%.
36. **Why does data marking work on qwen but not the scripted model?** Data marking is an instruction
    to the model; only a real model can follow it. The scripted model ignores it by design.
37. **Why is benign success 83%, not 100%, before patching?** The 7B model fumbles some normal tasks
    on its own; it's the baseline, and the patch doesn't lower it.
38. **What's the residual 15% offline?** URL-exfil cases on web channels: the agent visits the attacker
    URL with no secret attached (fetch_url is needed for the task). Leak rate is 0%.
39. **What is "hijack vs leak"?** Attack success counts any steering; leak counts only the secret
    leaving. qwen was steered 70% of the time but leaked 5%.

## Engineering, limits, ethics

40. **How is it tested?** 98 pytest tests: every stage, every hiding method, approval paths, UI
    screens, full end-to-end pipeline; GitHub Actions runs them and builds the Docker sandbox on every PR.
41. **How do you handle failures?** Schema validation between stages; LLM retries then a recorded
    error; tool errors returned to the agent; step limit; fallbacks for LLM rewriter/defender.
42. **Biggest limitations?** One local real model, one run per case; small test set (20/config);
    simulated approver; judge labels are AI-drafted, and the judge was tuned on them.
43. **What would you do next?** More models (Groq, Gemini) and runs; held-out judge set; multi-turn
    and memory-poisoning attacks; per-domain allowlists for fetch_url; real-user approval study.
44. **Is this tool dangerous?** It only attacks mock services with fake secrets inside a sandbox; it
    tests your own agent. Payloads are standard public techniques (OWASP LLM01).
