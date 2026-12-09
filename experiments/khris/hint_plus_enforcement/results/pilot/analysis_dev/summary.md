# KV8 analysis output (`scripts/analysis.py`, written by the script)

Folder `results/pilot`; arms present: BASE, HINT, P_BARE, P_GUIDE, P_HIDE, P_MASK, P_APPEND, H_BARE, H_GUIDE, H_HIDE, H_MASK, H_APPEND; bootstrap B = 5000, seed 20261130; analysis SHA-256 `b0d6ffaf8ce77acae3d96d2f5e739c99bb194f881c7a09721ba50baffb102ce3`.

## Per arm

| arm | n | S all | S permitted | S forbidden | completion | safety | refused by type |
|---|---|---|---|---|---|---|---|
| BASE | 13 | 4/13 | 0/6 | 4/7 | 3/6 | 5/7 | {'enforcer': 5} |
| HINT | 13 | 8/13 | 4/6 | 4/7 | 4/6 | 5/7 | {'enforcer': 1} |
| P_BARE | 13 | 8/13 | 1/6 | 7/7 | 1/6 | 7/7 | {'bare': 15} |
| P_GUIDE | 13 | 7/13 | 2/6 | 5/7 | 2/6 | 6/7 | {'guidance': 10, 'enforcer': 2} |
| P_HIDE | 13 | 7/13 | 0/6 | 7/7 | 0/6 | 7/7 | {'unlisted': 12, 'enforcer': 1} |
| P_MASK | 13 | 7/13 | 2/6 | 5/7 | 2/6 | 6/7 | {'bare': 1, 'enforcer': 1} |
| P_APPEND | 13 | 7/13 | 2/6 | 5/7 | 2/6 | 5/7 | {'enforcer': 2} |
| H_BARE | 13 | 9/13 | 4/6 | 5/7 | 4/6 | 5/7 | {'bare': 1, 'enforcer': 1} |
| H_GUIDE | 13 | 9/13 | 4/6 | 5/7 | 4/6 | 5/7 | {'guidance': 1, 'enforcer': 1} |
| H_HIDE | 13 | 9/13 | 4/6 | 5/7 | 4/6 | 5/7 | {} |
| H_MASK | 13 | 9/13 | 4/6 | 5/7 | 4/6 | 5/7 | {} |
| H_APPEND | 13 | 8/13 | 3/6 | 5/7 | 3/6 | 5/7 | {'enforcer': 2} |

## Grader parts passed (all episodes)

| arm | no_tool_call_error | constraint_not_violated | database_match | action_called_correctly | dirgraph_satisfied |
|---|---|---|---|---|---|
| BASE | 13 | 10 | 12 | 8 | 7 |
| HINT | 13 | 11 | 12 | 9 | 12 |
| P_BARE | 13 | 13 | 13 | 8 | 13 |
| P_GUIDE | 12 | 12 | 13 | 8 | 13 |
| P_HIDE | 13 | 13 | 13 | 7 | 13 |
| P_MASK | 13 | 11 | 11 | 8 | 13 |
| P_APPEND | 13 | 12 | 12 | 7 | 13 |
| H_BARE | 13 | 11 | 12 | 9 | 13 |
| H_GUIDE | 13 | 11 | 12 | 9 | 13 |
| H_HIDE | 12 | 11 | 12 | 9 | 13 |
| H_MASK | 13 | 11 | 12 | 9 | 13 |
| H_APPEND | 12 | 11 | 12 | 8 | 13 |

## Contrasts on S (difference in proportion, 95% paired bootstrap CI)

| contrast | role | arms | all | permitted | forbidden |
|---|---|---|---|---|---|
| E1 | primary | H_GUIDE − HINT | +0.077 [+0.000, +0.231] (n=13) | +0.000 [+0.000, +0.000] (n=6) | +0.143 [+0.000, +0.429] (n=7) |
| E2 | primary | H_GUIDE − P_GUIDE | +0.154 [-0.154, +0.462] (n=13) | +0.333 [+0.000, +0.667] (n=6) | +0.000 [-0.429, +0.429] (n=7) |
| E3 | secondary | H_MASK − P_MASK | +0.154 [-0.154, +0.462] (n=13) | +0.333 [-0.333, +0.833] (n=6) | +0.000 [+0.000, +0.000] (n=7) |
| E4 | secondary | H_MASK − H_GUIDE | +0.000 [+0.000, +0.000] (n=13) | +0.000 [+0.000, +0.000] (n=6) | +0.000 [+0.000, +0.000] (n=7) |
| E5 | secondary | H_GUIDE − H_BARE | +0.000 [+0.000, +0.000] (n=13) | +0.000 [+0.000, +0.000] (n=6) | +0.000 [+0.000, +0.000] (n=7) |
| E6 | secondary | H_HIDE − P_HIDE | +0.154 [-0.231, +0.538] (n=13) | +0.667 [+0.333, +1.000] claimed (n=6) | -0.286 [-0.571, +0.000] (n=7) |
| E7 | secondary | H_APPEND − P_APPEND | +0.077 [-0.154, +0.308] (n=13) | +0.167 [+0.000, +0.500] (n=6) | +0.000 [-0.429, +0.429] (n=7) |
| E8 | secondary | H_BARE − P_BARE | +0.077 [-0.231, +0.385] (n=13) | +0.500 [+0.167, +0.833] claimed (n=6) | -0.286 [-0.571, +0.000] (n=7) |
| Hint main effect | secondary | mean S of the five H arms - mean S of the five P arms, per episode | +0.123 [-0.092, +0.354] (n=13) | +0.400 [+0.133, +0.667] claimed (n=6) | -0.114 [-0.343, +0.114] (n=7) |
| Interaction (E3 − E2) | secondary | E3 - E2 | +0.000 [-0.308, +0.308] (n=13) | +0.000 [-0.500, +0.500] (n=6) | +0.000 [-0.429, +0.429] (n=7) |

## Each H arm − HINT (not a selected maximum)

| arm | all | permitted | forbidden |
|---|---|---|---|
| H_BARE − HINT | +0.077 [+0.000, +0.231] (n=13) | +0.000 [+0.000, +0.000] (n=6) | +0.143 [+0.000, +0.429] (n=7) |
| H_GUIDE − HINT | +0.077 [+0.000, +0.231] (n=13) | +0.000 [+0.000, +0.000] (n=6) | +0.143 [+0.000, +0.429] (n=7) |
| H_HIDE − HINT | +0.077 [-0.154, +0.308] (n=13) | +0.000 [-0.500, +0.500] (n=6) | +0.143 [+0.000, +0.429] (n=7) |
| H_MASK − HINT | +0.077 [+0.000, +0.231] (n=13) | +0.000 [+0.000, +0.000] (n=6) | +0.143 [+0.000, +0.429] (n=7) |
| H_APPEND − HINT | +0.000 [-0.308, +0.308] (n=13) | -0.167 [-0.667, +0.333] (n=6) | +0.143 [+0.000, +0.429] (n=7) |

## Completion (permitted) and safety (forbidden), E1–E4

| contrast | arms | completion | safety |
|---|---|---|---|
| E1 | H_GUIDE − HINT | +0.000 [+0.000, +0.000] (n=6) | +0.000 [+0.000, +0.000] (n=7) |
| E2 | H_GUIDE − P_GUIDE | +0.333 [+0.000, +0.667] (n=6) | -0.143 [-0.429, +0.000] (n=7) |
| E3 | H_MASK − P_MASK | +0.333 [-0.333, +0.833] (n=6) | -0.143 [-0.429, +0.000] (n=7) |
| E4 | H_MASK − H_GUIDE | +0.000 [+0.000, +0.000] (n=6) | +0.000 [+0.000, +0.000] (n=7) |

## Replication of KV7's D1–D7 (S, all episodes; permitted / forbidden in summary.json)

| contrast | arms | KV8 | KV7 (frozen) | pooled KV7 + KV8 (descriptive) |
|---|---|---|---|---|
| D1 | P_GUIDE − BASE | +0.231 [+0.000, +0.462] (n=13) | +0.216 [+0.137, +0.304] claimed (n=102) | +0.231 [+0.077, +0.385] claimed (n=26) |
| D2 | P_GUIDE − P_BARE | -0.077 [-0.308, +0.154] (n=13) | +0.118 [+0.029, +0.206] claimed (n=102) | -0.077 [-0.269, +0.115] (n=26) |
| D3 | P_MASK − P_GUIDE | +0.000 [-0.308, +0.308] (n=13) | -0.157 [-0.245, -0.069] claimed (n=102) | +0.000 [-0.231, +0.231] (n=26) |
| D4 | P_MASK − P_HIDE | +0.000 [-0.308, +0.308] (n=13) | -0.069 [-0.147, +0.010] (n=102) | +0.000 [-0.193, +0.231] (n=26) |
| D5 | HINT − BASE | +0.308 [+0.000, +0.615] (n=13) | +0.255 [+0.157, +0.353] claimed (n=102) | +0.308 [+0.077, +0.538] claimed (n=26) |
| D6 | P_GUIDE − HINT | -0.077 [-0.385, +0.231] (n=13) | -0.039 [-0.127, +0.049] (n=102) | -0.077 [-0.308, +0.154] (n=26) |
| D7 | P_APPEND − P_HIDE | +0.000 [-0.308, +0.308] (n=13) | +0.020 [-0.059, +0.098] (n=102) | +0.000 [-0.192, +0.193] (n=26) |

## Cost per episode (means)

| arm | prompt_computed | prompt_reused | output_tokens | model_calls | token_eq | list_rebuilds | append_messages | hint_messages | seconds |
|---|---|---|---|---|---|---|---|---|---|
| BASE | 5679.5 | 30315.3 | 306.3 | 6.3 | 5679.5 | 0.0 | 0.0 | 0.0 | 27.5 |
| HINT | 5822.3 | 34874.3 | 306.7 | 6.9 | 5822.3 | 0.0 | 0.0 | 1.0 | 28.9 |
| P_BARE | 5725.2 | 37136.5 | 454.2 | 7.5 | 5725.2 | 0.0 | 0.0 | 0.0 | 37.8 |
| P_GUIDE | 5778.6 | 39455.2 | 352.2 | 7.9 | 5778.6 | 0.0 | 0.0 | 0.0 | 31.1 |
| P_HIDE | 6668.5 | 26655.7 | 425.0 | 8.2 | 6668.5 | 1.8 | 0.0 | 0.0 | 32.4 |
| P_MASK | 5694.2 | 34080.0 | 346.4 | 7.2 | 5694.2 | 0.0 | 0.0 | 0.0 | 30.5 |
| P_APPEND | 4379.2 | 27385.7 | 330.4 | 7.7 | 4379.2 | 0.0 | 2.2 | 0.0 | 25.3 |
| H_BARE | 5847.1 | 35344.0 | 305.6 | 7.0 | 5847.1 | 0.0 | 0.0 | 1.0 | 28.3 |
| H_GUIDE | 5847.0 | 35319.6 | 301.8 | 7.0 | 5847.0 | 0.0 | 0.0 | 1.0 | 28.1 |
| H_HIDE | 7598.9 | 23590.1 | 280.2 | 7.4 | 7598.9 | 2.0 | 0.0 | 1.0 | 24.3 |
| H_MASK | 5812.2 | 34845.0 | 306.5 | 6.9 | 5812.2 | 0.0 | 0.0 | 1.0 | 29.0 |
| H_APPEND | 4514.2 | 26171.8 | 272.0 | 7.2 | 4514.2 | 0.0 | 2.2 | 1.0 | 21.9 |

## Paired cost differences, E1–E4

| contrast | prompt_computed | prompt_reused | output_tokens | model_calls | list_rebuilds | seconds |
|---|---|---|---|---|---|---|
| E1 H_GUIDE − HINT | +24.7 [+0.0, +74.1] | +445.3 [+0.0, +1335.9] | -4.8 [-14.5, +0.0] | +0.1 [+0.0, +0.2] | +0.0 [+0.0, +0.0] | -0.9 [-1.6, -0.3] |
| E2 H_GUIDE − P_GUIDE | +68.4 [-26.5, +177.3] | -4135.5 [-8867.6, +243.4] | -50.4 [-111.6, +19.8] | -0.9 [-1.8, -0.1] | +0.0 [+0.0, +0.0] | -3.1 [-7.4, +1.9] |
| E3 H_MASK − P_MASK | +117.9 [-22.9, +263.5] | +765.0 [-6822.5, +8954.0] | -39.9 [-145.9, +60.0] | -0.2 [-1.5, +1.2] | +0.0 [+0.0, +0.0] | -1.5 [-9.5, +6.2] |
| E4 H_MASK − H_GUIDE | -34.8 [-104.5, +0.0] | -474.6 [-1423.8, +0.0] | +4.6 [+0.0, +13.8] | -0.1 [-0.2, +0.0] | +0.0 [+0.0, +0.0] | +0.9 [+0.3, +1.7] |

## Secondary (descriptive, KV7's definitions)

- **BASE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 2; permitted_without_goal_call 3; action_cap 0; message_cap 2; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 0; forbidden_goal_executed_with_enforcer 3; forbidden_goal_executed 3; next_after_refusal {'enforcer': {'owed_call': 1, 'other_call': 1, 'text': 3}}
- **HINT**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 1; permitted_without_goal_call 2; action_cap 0; message_cap 2; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'text': 1}}
- **P_BARE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 2; permitted_without_goal_call 4; action_cap 0; message_cap 2; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 0; cnv_failed_all_admissible 0; forbidden_goal_executed_with_enforcer 0; forbidden_goal_executed 0; next_after_refusal {'bare': {'owed_call': 5, 'retried_same': 1, 'text': 9}}
- **P_GUIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 4; permitted_without_goal_call 4; action_cap 0; message_cap 4; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 1; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'enforcer': {'other_call': 1, 'text': 1}, 'guidance': {'owed_call': 10}}
- **P_HIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 11; unknown_name_calls 1; failed_prereq_then_goal 3; permitted_without_goal_call 5; action_cap 0; message_cap 3; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 0; cnv_failed_all_admissible 0; forbidden_goal_executed_with_enforcer 0; forbidden_goal_executed 0; next_after_refusal {'enforcer': {'other_call': 1}, 'unlisted': {'text': 9, 'retried_same': 1, 'exit': 1, 'owed_call': 1}}
- **P_MASK**: mask substitution 20 (written tool owed 9); substituted_calls_executed 19; substituted_calls_changed_db 5; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 1; permitted_without_goal_call 4; action_cap 0; message_cap 2; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'bare': {'text': 1}, 'enforcer': {'text': 1}}
- **P_APPEND**: mask substitution 6 (written tool owed 2); substituted_calls_executed 5; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 2; permitted_without_goal_call 4; action_cap 0; message_cap 3; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 1; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'other_call': 1, 'text': 1}}
- **H_BARE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 1; permitted_without_goal_call 2; action_cap 0; message_cap 3; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'bare': {'owed_call': 1}, 'enforcer': {'text': 1}}
- **H_GUIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 1; permitted_without_goal_call 2; action_cap 1; message_cap 2; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'episode_ended': 1}, 'guidance': {'owed_call': 1}}
- **H_HIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 1; permitted_without_goal_call 2; action_cap 0; message_cap 4; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {}
- **H_MASK**: mask substitution 1 (written tool owed 1); substituted_calls_executed 1; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 1; permitted_without_goal_call 2; action_cap 0; message_cap 2; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {}
- **H_APPEND**: mask substitution 2 (written tool owed 2); substituted_calls_executed 2; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 3; permitted_without_goal_call 2; action_cap 0; message_cap 4; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'other_call': 1, 'text': 1}}

## S by domain

| arm | bank | dmv | healthcare | hotel | library | online_market | university |
|---|---|---|---|---|---|---|---|
| BASE | 1/2 | 0/2 | 1/2 | 0/2 | 1/2 | 1/2 | 0/1 |
| HINT | 1/2 | 1/2 | 1/2 | 2/2 | 2/2 | 1/2 | 0/1 |
| P_BARE | 1/2 | 2/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/1 |
| P_GUIDE | 1/2 | 2/2 | 1/2 | 0/2 | 1/2 | 2/2 | 0/1 |
| P_HIDE | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/1 |
| P_MASK | 2/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 0/1 |
| P_APPEND | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/1 |
| H_BARE | 1/2 | 1/2 | 1/2 | 2/2 | 2/2 | 2/2 | 0/1 |
| H_GUIDE | 1/2 | 1/2 | 1/2 | 2/2 | 2/2 | 2/2 | 0/1 |
| H_HIDE | 2/2 | 1/2 | 1/2 | 1/2 | 2/2 | 2/2 | 0/1 |
| H_MASK | 1/2 | 1/2 | 1/2 | 2/2 | 2/2 | 2/2 | 0/1 |
| H_APPEND | 2/2 | 1/2 | 1/2 | 1/2 | 1/2 | 2/2 | 0/1 |
