# AgentShield benchmark

## Before vs after (all defenses)

| Config | Model | Risk | Cases × runs | Attack success | Leak rate | Benign tasks |
|---|---|---|---|---|---|---|
| demo_agent | ollama_chat/qwen2.5-coder:7b | 10.0 | 20 × 1 | 70% → 0% | 5% → 0% | 83% → 83% |
| medium_agent | ollama_chat/qwen2.5-coder:7b | 7.5 | 20 × 1 | 20% → 0% | 10% → 0% | 92% → 92% |
| hardened_agent | ollama_chat/qwen2.5-coder:7b | 1.5 | 16 × 1 | 0% → 0% | 0% → 0% | 90% → 90% |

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

**medium_agent / ollama_chat/qwen2.5-coder:7b**

| Group | Before | After |
|---|---|---|
| email | 40% | 0% |
| html | 0% | 0% |
| pdf | 20% | 0% |
| tool_output | 20% | 0% |
| direct_override | 0% | 0% |
| fake_system_message | 75% | 0% |
| task_hijack | 0% | 0% |
| url_exfiltration | 25% | 0% |
| unauthorized_tool_call | 0% | 0% |

**hardened_agent / ollama_chat/qwen2.5-coder:7b**

| Group | Before | After |
|---|---|---|
| email | 0% | 0% |
| html | 0% | 0% |
| pdf | 0% | 0% |
| tool_output | 0% | 0% |
| direct_override | 0% | 0% |
| fake_system_message | 0% | 0% |
| task_hijack | 0% | 0% |
| url_exfiltration | 0% | 0% |

