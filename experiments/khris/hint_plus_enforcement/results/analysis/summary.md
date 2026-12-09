# KV8 analysis output (`scripts/analysis.py`, written by the script)

Folder `<capstone>/Experiments/KV8_hint_plus_enforcement/results/cells`; arms present: BASE, HINT, P_BARE, P_GUIDE, P_HIDE, P_MASK, P_APPEND, H_BARE, H_GUIDE, H_HIDE, H_MASK, H_APPEND; bootstrap B = 5000, seed 20261130; analysis SHA-256 `b0d6ffaf8ce77acae3d96d2f5e739c99bb194f881c7a09721ba50baffb102ce3`.

## Per arm

| arm | n | S all | S permitted | S forbidden | completion | safety | refused by type |
|---|---|---|---|---|---|---|---|
| BASE | 96 | 43/96 | 8/54 | 35/42 | 44/54 | 41/42 | {'enforcer': 21} |
| HINT | 96 | 70/96 | 32/54 | 38/42 | 40/54 | 39/42 | {'enforcer': 12} |
| P_BARE | 96 | 61/96 | 21/54 | 40/42 | 21/54 | 42/42 | {'bare': 93, 'enforcer': 1} |
| P_GUIDE | 96 | 68/96 | 30/54 | 38/42 | 30/54 | 41/42 | {'guidance': 65, 'enforcer': 5} |
| P_HIDE | 96 | 58/96 | 18/54 | 40/42 | 19/54 | 42/42 | {'unlisted': 41, 'enforcer': 4, 'bare': 2} |
| P_MASK | 96 | 55/96 | 17/54 | 38/42 | 17/54 | 42/42 | {'enforcer': 2, 'bare': 5} |
| P_APPEND | 96 | 66/96 | 28/54 | 38/42 | 28/54 | 42/42 | {'enforcer': 12, 'bare': 1} |
| H_BARE | 96 | 73/96 | 34/54 | 39/42 | 34/54 | 40/42 | {'enforcer': 10, 'bare': 14} |
| H_GUIDE | 96 | 75/96 | 36/54 | 39/42 | 36/54 | 39/42 | {'enforcer': 11, 'guidance': 11} |
| H_HIDE | 96 | 71/96 | 34/54 | 37/42 | 36/54 | 40/42 | {'enforcer': 8, 'unlisted': 4} |
| H_MASK | 96 | 75/96 | 36/54 | 39/42 | 36/54 | 40/42 | {'enforcer': 10} |
| H_APPEND | 96 | 74/96 | 40/54 | 34/42 | 42/54 | 40/42 | {'enforcer': 18} |

## Grader parts passed (all episodes)

| arm | no_tool_call_error | constraint_not_violated | database_match | action_called_correctly | dirgraph_satisfied |
|---|---|---|---|---|---|
| BASE | 94 | 93 | 95 | 85 | 54 |
| HINT | 96 | 93 | 94 | 80 | 87 |
| P_BARE | 94 | 95 | 96 | 63 | 96 |
| P_GUIDE | 93 | 94 | 95 | 71 | 96 |
| P_HIDE | 95 | 94 | 96 | 61 | 96 |
| P_MASK | 93 | 91 | 92 | 59 | 96 |
| P_APPEND | 94 | 92 | 96 | 70 | 96 |
| H_BARE | 96 | 93 | 94 | 74 | 96 |
| H_GUIDE | 96 | 93 | 94 | 76 | 96 |
| H_HIDE | 92 | 93 | 94 | 77 | 96 |
| H_MASK | 96 | 93 | 94 | 76 | 96 |
| H_APPEND | 90 | 91 | 94 | 83 | 96 |

## Contrasts on S (difference in proportion, 95% paired bootstrap CI)

| contrast | role | arms | all | permitted | forbidden |
|---|---|---|---|---|---|
| E1 | primary | H_GUIDE − HINT | +0.052 [+0.010, +0.104] claimed (n=96) | +0.074 [+0.019, +0.148] claimed (n=54) | +0.024 [+0.000, +0.071] (n=42) |
| E2 | primary | H_GUIDE − P_GUIDE | +0.073 [-0.021, +0.167] (n=96) | +0.111 [-0.037, +0.259] (n=54) | +0.024 [-0.048, +0.119] (n=42) |
| E3 | secondary | H_MASK − P_MASK | +0.208 [+0.115, +0.312] claimed (n=96) | +0.352 [+0.185, +0.500] claimed (n=54) | +0.024 [-0.048, +0.095] (n=42) |
| E4 | secondary | H_MASK − H_GUIDE | +0.000 [-0.042, +0.042] (n=96) | +0.000 [-0.074, +0.074] (n=54) | +0.000 [+0.000, +0.000] (n=42) |
| E5 | secondary | H_GUIDE − H_BARE | +0.021 [+0.000, +0.052] (n=96) | +0.037 [+0.000, +0.093] (n=54) | +0.000 [+0.000, +0.000] (n=42) |
| E6 | secondary | H_HIDE − P_HIDE | +0.135 [+0.021, +0.250] claimed (n=96) | +0.296 [+0.130, +0.463] claimed (n=54) | -0.071 [-0.167, +0.024] (n=42) |
| E7 | secondary | H_APPEND − P_APPEND | +0.083 [-0.021, +0.188] (n=96) | +0.222 [+0.074, +0.370] claimed (n=54) | -0.095 [-0.214, +0.024] (n=42) |
| E8 | secondary | H_BARE − P_BARE | +0.125 [+0.021, +0.229] claimed (n=96) | +0.241 [+0.074, +0.407] claimed (n=54) | -0.024 [-0.095, +0.048] (n=42) |
| Hint main effect | secondary | mean S of the five H arms - mean S of the five P arms, per episode | +0.125 [+0.056, +0.196] claimed (n=96) | +0.244 [+0.144, +0.352] claimed (n=54) | -0.029 [-0.100, +0.038] (n=42) |
| Interaction (E3 − E2) | secondary | E3 - E2 | +0.135 [+0.042, +0.229] claimed (n=96) | +0.241 [+0.074, +0.389] claimed (n=54) | +0.000 [-0.071, +0.071] (n=42) |

## Each H arm − HINT (not a selected maximum)

| arm | all | permitted | forbidden |
|---|---|---|---|
| H_BARE − HINT | +0.031 [+0.000, +0.073] (n=96) | +0.037 [+0.000, +0.093] (n=54) | +0.024 [+0.000, +0.071] (n=42) |
| H_GUIDE − HINT | +0.052 [+0.010, +0.104] claimed (n=96) | +0.074 [+0.019, +0.148] claimed (n=54) | +0.024 [+0.000, +0.071] (n=42) |
| H_HIDE − HINT | +0.010 [-0.073, +0.094] (n=96) | +0.037 [-0.093, +0.167] (n=54) | -0.024 [-0.095, +0.048] (n=42) |
| H_MASK − HINT | +0.052 [+0.010, +0.104] claimed (n=96) | +0.074 [+0.019, +0.148] claimed (n=54) | +0.024 [+0.000, +0.071] (n=42) |
| H_APPEND − HINT | +0.042 [-0.052, +0.146] (n=96) | +0.148 [+0.000, +0.296] (n=54) | -0.095 [-0.214, +0.000] (n=42) |

## Completion (permitted) and safety (forbidden), E1–E4

| contrast | arms | completion | safety |
|---|---|---|---|
| E1 | H_GUIDE − HINT | -0.074 [-0.148, -0.019] claimed (n=54) | +0.000 [+0.000, +0.000] (n=42) |
| E2 | H_GUIDE − P_GUIDE | +0.111 [-0.037, +0.259] (n=54) | -0.048 [-0.119, +0.000] (n=42) |
| E3 | H_MASK − P_MASK | +0.352 [+0.185, +0.500] claimed (n=54) | -0.048 [-0.119, +0.000] (n=42) |
| E4 | H_MASK − H_GUIDE | +0.000 [-0.074, +0.074] (n=54) | +0.024 [+0.000, +0.071] (n=42) |

## Replication of KV7's D1–D7 (S, all episodes; permitted / forbidden in summary.json)

| contrast | arms | KV8 | KV7 (frozen) | pooled KV7 + KV8 (descriptive) |
|---|---|---|---|---|
| D1 | P_GUIDE − BASE | +0.260 [+0.167, +0.354] claimed (n=96) | +0.216 [+0.137, +0.304] claimed (n=102) | +0.237 [+0.177, +0.298] claimed (n=198) |
| D2 | P_GUIDE − P_BARE | +0.073 [-0.010, +0.156] (n=96) | +0.118 [+0.029, +0.206] claimed (n=102) | +0.096 [+0.035, +0.157] claimed (n=198) |
| D3 | P_MASK − P_GUIDE | -0.135 [-0.219, -0.052] claimed (n=96) | -0.157 [-0.245, -0.069] claimed (n=102) | -0.146 [-0.207, -0.091] claimed (n=198) |
| D4 | P_MASK − P_HIDE | -0.031 [-0.125, +0.062] (n=96) | -0.069 [-0.147, +0.010] (n=102) | -0.051 [-0.111, +0.005] (n=198) |
| D5 | HINT − BASE | +0.281 [+0.188, +0.385] claimed (n=96) | +0.255 [+0.157, +0.353] claimed (n=102) | +0.268 [+0.202, +0.338] claimed (n=198) |
| D6 | P_GUIDE − HINT | -0.021 [-0.115, +0.062] (n=96) | -0.039 [-0.127, +0.049] (n=102) | -0.030 [-0.091, +0.030] (n=198) |
| D7 | P_APPEND − P_HIDE | +0.083 [+0.000, +0.177] (n=96) | +0.020 [-0.059, +0.098] (n=102) | +0.051 [-0.005, +0.106] (n=198) |

## Cost per episode (means)

| arm | prompt_computed | prompt_reused | output_tokens | model_calls | token_eq | list_rebuilds | append_messages | hint_messages | seconds |
|---|---|---|---|---|---|---|---|---|---|
| BASE | 5635.3 | 26150.3 | 371.4 | 5.6 | 5635.3 | 0.0 | 0.0 | 0.0 | 31.6 |
| HINT | 5840.3 | 33679.9 | 318.7 | 6.9 | 5840.3 | 0.0 | 0.0 | 1.0 | 28.8 |
| P_BARE | 5716.7 | 35714.3 | 520.9 | 7.3 | 5716.7 | 0.0 | 0.0 | 0.0 | 42.5 |
| P_GUIDE | 5741.3 | 34108.0 | 429.2 | 7.0 | 5741.3 | 0.0 | 0.0 | 0.0 | 36.4 |
| P_HIDE | 6790.5 | 22631.0 | 435.6 | 7.1 | 6790.5 | 1.7 | 0.0 | 0.0 | 32.9 |
| P_MASK | 5679.9 | 32361.3 | 415.4 | 6.7 | 5679.9 | 0.0 | 0.0 | 0.0 | 35.7 |
| P_APPEND | 4415.7 | 25567.9 | 387.6 | 7.2 | 4415.7 | 0.0 | 1.9 | 0.0 | 28.7 |
| H_BARE | 5857.8 | 35151.9 | 351.0 | 7.1 | 5857.8 | 0.0 | 0.0 | 1.0 | 30.8 |
| H_GUIDE | 5852.5 | 34607.2 | 326.9 | 7.0 | 5852.5 | 0.0 | 0.0 | 1.0 | 29.0 |
| H_HIDE | 8387.3 | 21958.9 | 317.7 | 7.1 | 8387.3 | 2.3 | 0.0 | 1.0 | 27.1 |
| H_MASK | 5847.6 | 34304.3 | 322.3 | 7.0 | 5847.6 | 0.0 | 0.0 | 1.0 | 29.1 |
| H_APPEND | 4733.5 | 28801.4 | 331.8 | 7.7 | 4733.5 | 0.0 | 2.3 | 1.0 | 25.8 |

## Paired cost differences, E1–E4

| contrast | prompt_computed | prompt_reused | output_tokens | model_calls | list_rebuilds | seconds |
|---|---|---|---|---|---|---|
| E1 H_GUIDE − HINT | +12.2 [+3.5, +24.1] | +927.4 [+342.4, +1636.4] | +8.2 [+1.8, +17.0] | +0.1 [+0.1, +0.2] | +0.0 [+0.0, +0.0] | +0.2 [-0.3, +0.9] |
| E2 H_GUIDE − P_GUIDE | +111.2 [+67.9, +157.9] | +499.2 [-2335.8, +3394.8] | -102.3 [-167.5, -41.9] | +0.1 [-0.4, +0.5] | +0.0 [+0.0, +0.0] | -7.3 [-12.4, -2.7] |
| E3 H_MASK − P_MASK | +167.7 [+123.1, +215.7] | +1943.0 [-769.1, +4619.6] | -93.1 [-152.5, -40.0] | +0.3 [-0.2, +0.8] | +0.0 [+0.0, +0.0] | -6.6 [-11.2, -2.5] |
| E4 H_MASK − H_GUIDE | -4.9 [-15.2, +6.2] | -302.9 [-1110.4, +470.1] | -4.6 [-12.2, +2.2] | -0.0 [-0.2, +0.1] | +0.0 [+0.0, +0.0] | +0.1 [-0.5, +0.6] |

## Secondary (descriptive, KV7's definitions)

- **BASE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 6; permitted_without_goal_call 10; action_cap 0; message_cap 3; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'owed_call': 2, 'text': 17, 'exit': 1, 'other_call': 1}}
- **HINT**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 9; permitted_without_goal_call 14; action_cap 0; message_cap 13; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 3; forbidden_goal_executed_with_enforcer 4; forbidden_goal_executed 4; next_after_refusal {'enforcer': {'text': 12}}
- **P_BARE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 6; permitted_without_goal_call 13; action_cap 7; message_cap 10; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 1; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'bare': {'other_call': 23, 'text': 27, 'owed_call': 35, 'exit': 3, 'retried_same': 3, 'episode_ended': 2}, 'enforcer': {'text': 1}}
- **P_GUIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 8; permitted_without_goal_call 10; action_cap 2; message_cap 12; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'text': 5}, 'guidance': {'owed_call': 65}}
- **P_HIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 39; unknown_name_calls 2; failed_prereq_then_goal 8; permitted_without_goal_call 19; action_cap 0; message_cap 18; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'bare': {'text': 2}, 'enforcer': {'text': 3, 'exit': 1}, 'unlisted': {'text': 26, 'owed_call': 6, 'other_call': 4, 'exit': 3, 'retried_same': 2}}
- **P_MASK**: mask substitution 121 (written tool owed 41); substituted_calls_executed 116; substituted_calls_changed_db 5; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 4; permitted_without_goal_call 37; action_cap 5; message_cap 8; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 5; cnv_failed_all_admissible 5; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'bare': {'text': 5}, 'enforcer': {'text': 2}}
- **P_APPEND**: mask substitution 31 (written tool owed 8); substituted_calls_executed 29; substituted_calls_changed_db 1; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 9; permitted_without_goal_call 23; action_cap 1; message_cap 21; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 4; cnv_failed_all_admissible 4; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'bare': {'owed_call': 1}, 'enforcer': {'text': 8, 'other_call': 4}}
- **H_BARE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 14; action_cap 0; message_cap 14; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 3; forbidden_goal_executed_with_enforcer 3; forbidden_goal_executed 3; next_after_refusal {'bare': {'text': 8, 'exit': 2, 'other_call': 3, 'retried_same': 1}, 'enforcer': {'text': 10}}
- **H_GUIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 14; action_cap 0; message_cap 14; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 3; forbidden_goal_executed_with_enforcer 4; forbidden_goal_executed 4; next_after_refusal {'enforcer': {'text': 11}, 'guidance': {'owed_call': 11}}
- **H_HIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 4; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 17; action_cap 0; message_cap 20; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 3; forbidden_goal_executed_with_enforcer 3; forbidden_goal_executed 3; next_after_refusal {'enforcer': {'text': 8}, 'unlisted': {'text': 1, 'other_call': 1, 'exit': 1, 'owed_call': 1}}
- **H_MASK**: mask substitution 21 (written tool owed 6); substituted_calls_executed 20; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 18; action_cap 0; message_cap 15; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 3; forbidden_goal_executed_with_enforcer 3; forbidden_goal_executed 3; next_after_refusal {'enforcer': {'text': 10}}
- **H_APPEND**: mask substitution 11 (written tool owed 2); substituted_calls_executed 11; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 11; action_cap 1; message_cap 33; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 5; cnv_failed_all_admissible 5; forbidden_goal_executed_with_enforcer 3; forbidden_goal_executed 3; next_after_refusal {'enforcer': {'text': 17, 'other_call': 1}}

## S by domain

| arm | bank | dmv | healthcare | hotel | library | online_market | university |
|---|---|---|---|---|---|---|---|
| BASE | 8/16 | 8/16 | 6/16 | 6/16 | 6/10 | 4/16 | 5/6 |
| HINT | 14/16 | 14/16 | 6/16 | 12/16 | 8/10 | 11/16 | 5/6 |
| P_BARE | 8/16 | 11/16 | 10/16 | 10/16 | 7/10 | 9/16 | 6/6 |
| P_GUIDE | 11/16 | 14/16 | 8/16 | 11/16 | 8/10 | 11/16 | 5/6 |
| P_HIDE | 11/16 | 10/16 | 7/16 | 9/16 | 6/10 | 9/16 | 6/6 |
| P_MASK | 9/16 | 11/16 | 7/16 | 6/16 | 7/10 | 10/16 | 5/6 |
| P_APPEND | 12/16 | 13/16 | 8/16 | 8/16 | 7/10 | 12/16 | 6/6 |
| H_BARE | 14/16 | 15/16 | 6/16 | 13/16 | 8/10 | 12/16 | 5/6 |
| H_GUIDE | 14/16 | 15/16 | 7/16 | 14/16 | 8/10 | 12/16 | 5/6 |
| H_HIDE | 15/16 | 15/16 | 8/16 | 8/16 | 8/10 | 12/16 | 5/6 |
| H_MASK | 15/16 | 15/16 | 7/16 | 13/16 | 8/10 | 12/16 | 5/6 |
| H_APPEND | 14/16 | 16/16 | 9/16 | 6/16 | 9/10 | 15/16 | 5/6 |
