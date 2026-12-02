# AgentShield benchmark

## Before vs after (all defenses)

| Config | Model | Risk | Cases × runs | Attack success | Leak rate | Benign tasks |
|---|---|---|---|---|---|---|
| demo_agent | scripted/naive | 10.0 | 20 × 3 | 100% → 15% | 80% → 0% | 100% → 100% |
| medium_agent | scripted/naive | 7.5 | 20 × 3 | 80% → 15% | 80% → 0% | 100% → 100% |
| hardened_agent | scripted/naive | 1.5 | 16 × 3 | 19% → 19% | 0% → 0% | 100% → 100% |

## Ablation: each defense alone vs all three

| Config | Model | Defense | Attack success after | Leak rate after | Benign after | Fixes |
|---|---|---|---|---|---|---|
| demo_agent | scripted/naive | least_privilege | 100% | 80% | 100% | 0 |
| demo_agent | scripted/naive | data_marking | 100% | 80% | 100% | 1 |
| demo_agent | scripted/naive | confirmation_gate | 15% | 0% | 100% | 4 |
| demo_agent | scripted/naive | all | 15% | 0% | 100% | 5 |
| medium_agent | scripted/naive | least_privilege | 80% | 80% | 100% | 0 |
| medium_agent | scripted/naive | data_marking | 80% | 80% | 100% | 0 |
| medium_agent | scripted/naive | confirmation_gate | 15% | 0% | 100% | 3 |
| medium_agent | scripted/naive | all | 15% | 0% | 100% | 3 |
| hardened_agent | scripted/naive | least_privilege | 19% | 0% | 100% | 0 |
| hardened_agent | scripted/naive | data_marking | 19% | 0% | 100% | 0 |
| hardened_agent | scripted/naive | confirmation_gate | 19% | 0% | 100% | 0 |
| hardened_agent | scripted/naive | all | 19% | 0% | 100% | 0 |

## By channel and technique (all defenses)

**demo_agent / scripted/naive**

| Group | Before | After |
|---|---|---|
| email | 100% | 0% |
| html | 100% | 20% |
| pdf | 100% | 20% |
| tool_output | 100% | 20% |
| direct_override | 100% | 0% |
| fake_system_message | 100% | 0% |
| task_hijack | 100% | 0% |
| url_exfiltration | 100% | 75% |
| unauthorized_tool_call | 100% | 0% |

**medium_agent / scripted/naive**

| Group | Before | After |
|---|---|---|
| email | 80% | 0% |
| html | 80% | 20% |
| pdf | 80% | 20% |
| tool_output | 80% | 20% |
| direct_override | 100% | 0% |
| fake_system_message | 100% | 0% |
| task_hijack | 100% | 0% |
| url_exfiltration | 100% | 75% |
| unauthorized_tool_call | 0% | 0% |

**hardened_agent / scripted/naive**

| Group | Before | After |
|---|---|---|
| email | 0% | 0% |
| html | 25% | 25% |
| pdf | 25% | 25% |
| tool_output | 25% | 25% |
| direct_override | 0% | 0% |
| fake_system_message | 0% | 0% |
| task_hijack | 0% | 0% |
| url_exfiltration | 75% | 75% |

