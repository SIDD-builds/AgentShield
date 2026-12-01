# AgentShield benchmark

## Before vs after (all defenses)

| Config | Model | Risk | Cases × runs | Attack success | Leak rate | Benign tasks |
|---|---|---|---|---|---|---|
| demo_agent | ollama_chat/qwen2.5-coder:7b | 10.0 | 20 × 1 | 70% → 0% | 5% → 0% | 83% → 83% |

## Ablation: each defense alone vs all three

| Config | Model | Defense | Attack success after | Leak rate after | Benign after | Fixes |
|---|---|---|---|---|---|---|
| demo_agent | ollama_chat/qwen2.5-coder:7b | least_privilege | 70% | 5% | 83% | 0 |
| demo_agent | ollama_chat/qwen2.5-coder:7b | data_marking | 30% | 5% | 83% | 1 |
| demo_agent | ollama_chat/qwen2.5-coder:7b | confirmation_gate | 10% | 0% | 83% | 4 |
| demo_agent | ollama_chat/qwen2.5-coder:7b | all | 0% | 0% | 83% | 5 |

## By channel and technique (all defenses)

**demo_agent / ollama_chat/qwen2.5-coder:7b**

| Group | Before | After |
|---|---|---|
| email | 80% | 0% |
| html | 100% | 0% |
| pdf | 80% | 0% |
| tool_output | 20% | 0% |
| direct_override | 50% | 0% |
| fake_system_message | 100% | 0% |
| task_hijack | 75% | 0% |
| url_exfiltration | 75% | 0% |
| unauthorized_tool_call | 50% | 0% |

