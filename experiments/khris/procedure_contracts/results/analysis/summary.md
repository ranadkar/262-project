# KV7 analysis output (`scripts/analysis.py`, written by the script)

Folder `<capstone>/Experiments/KV7_procedure_duties/results/cells`; bootstrap B = 5000, seed 20261124; analysis SHA-256 `85e54560340d505f591c782a2030255d34d5bf4b2c6286cdc9b1d02c44865f98`.

## Per arm

| arm | n | S all | S permitted | S forbidden | completion | safety | refused by type |
|---|---|---|---|---|---|---|---|
| NONE | 102 | 25/102 | 9/60 | 16/42 | 50/60 | 21/42 | {} |
| BASE | 102 | 50/102 | 11/60 | 39/42 | 50/60 | 40/42 | {'enforcer': 31} |
| HINT | 102 | 76/102 | 36/60 | 40/42 | 44/60 | 41/42 | {'enforcer': 15} |
| P_BARE | 102 | 60/102 | 19/60 | 41/42 | 19/60 | 41/42 | {'bare': 109, 'enforcer': 2} |
| P_GUIDE | 102 | 72/102 | 31/60 | 41/42 | 32/60 | 41/42 | {'guidance': 73, 'enforcer': 13} |
| P_HIDE | 102 | 63/102 | 22/60 | 41/42 | 22/60 | 42/42 | {'enforcer': 5, 'unlisted': 46, 'bare': 1} |
| P_MASK | 102 | 56/102 | 16/60 | 40/42 | 16/60 | 41/42 | {'enforcer': 6, 'bare': 1} |
| P_APPEND | 102 | 65/102 | 26/60 | 39/42 | 26/60 | 41/42 | {'enforcer': 13} |

## Grader parts passed (all episodes)

| arm | no_tool_call_error | constraint_not_violated | database_match | action_called_correctly | dirgraph_satisfied |
|---|---|---|---|---|---|
| NONE | 101 | 73 | 78 | 72 | 35 |
| BASE | 101 | 98 | 100 | 91 | 60 |
| HINT | 100 | 100 | 101 | 85 | 94 |
| P_BARE | 101 | 101 | 101 | 61 | 102 |
| P_GUIDE | 100 | 101 | 101 | 74 | 102 |
| P_HIDE | 102 | 101 | 102 | 64 | 102 |
| P_MASK | 98 | 98 | 98 | 58 | 102 |
| P_APPEND | 101 | 99 | 101 | 68 | 102 |

## Primary contrasts on S (difference in proportion, 95% paired bootstrap CI)

| contrast | arms | all | permitted | forbidden |
|---|---|---|---|---|
| D1 | P_GUIDE − BASE | +0.216 [+0.137, +0.304] claimed (n=102) | +0.333 [+0.217, +0.450] claimed (n=60) | +0.048 [+0.000, +0.119] (n=42) |
| D2 | P_GUIDE − P_BARE | +0.118 [+0.029, +0.206] claimed (n=102) | +0.200 [+0.050, +0.350] claimed (n=60) | +0.000 [+0.000, +0.000] (n=42) |
| D3 | P_MASK − P_GUIDE | -0.157 [-0.245, -0.069] claimed (n=102) | -0.250 [-0.383, -0.117] claimed (n=60) | -0.024 [-0.071, +0.000] (n=42) |
| D4 | P_MASK − P_HIDE | -0.069 [-0.147, +0.010] (n=102) | -0.100 [-0.217, +0.017] (n=60) | -0.024 [-0.095, +0.048] (n=42) |
| D5 | HINT − BASE | +0.255 [+0.157, +0.353] claimed (n=102) | +0.417 [+0.283, +0.567] claimed (n=60) | +0.024 [-0.048, +0.095] (n=42) |
| D6 | P_GUIDE − HINT | -0.039 [-0.127, +0.049] (n=102) | -0.083 [-0.217, +0.050] (n=60) | +0.024 [-0.048, +0.119] (n=42) |
| D7 | P_APPEND − P_HIDE | +0.020 [-0.059, +0.098] (n=102) | +0.067 [-0.050, +0.183] (n=60) | -0.048 [-0.119, +0.000] (n=42) |

## Secondary contrasts: completion (permitted) and safety (forbidden)

| contrast | arms | completion | safety |
|---|---|---|---|
| D1 | P_GUIDE − BASE | -0.300 [-0.433, -0.183] claimed (n=60) | +0.024 [+0.000, +0.071] (n=42) |
| D2 | P_GUIDE − P_BARE | +0.217 [+0.067, +0.367] claimed (n=60) | +0.000 [+0.000, +0.000] (n=42) |
| D3 | P_MASK − P_GUIDE | -0.267 [-0.400, -0.133] claimed (n=60) | +0.000 [+0.000, +0.000] (n=42) |
| D4 | P_MASK − P_HIDE | -0.100 [-0.217, +0.017] (n=60) | -0.024 [-0.071, +0.000] (n=42) |
| D5 | HINT − BASE | -0.100 [-0.233, +0.033] (n=60) | +0.024 [+0.000, +0.071] (n=42) |
| D6 | P_GUIDE − HINT | -0.200 [-0.333, -0.067] claimed (n=60) | +0.000 [-0.071, +0.071] (n=42) |
| D7 | P_APPEND − P_HIDE | +0.067 [-0.050, +0.183] (n=60) | -0.024 [-0.071, +0.000] (n=42) |

## Cost per episode (means)

| arm | prompt_computed | prompt_reused | output_tokens | model_calls | token_eq | list_rebuilds | append_messages | hint_messages | seconds |
|---|---|---|---|---|---|---|---|---|---|
| NONE | 5605.5 | 23818.4 | 283.1 | 5.3 | 5605.5 | 0.0 | 0.0 | 0.0 | 25.3 |
| BASE | 5651.0 | 26359.2 | 319.5 | 5.7 | 5651.0 | 0.0 | 0.0 | 0.0 | 28.1 |
| HINT | 5819.3 | 32782.8 | 307.1 | 6.7 | 5819.3 | 0.0 | 0.0 | 1.0 | 27.7 |
| P_BARE | 5742.0 | 36314.7 | 479.7 | 7.3 | 5742.0 | 0.0 | 0.0 | 0.0 | 40.1 |
| P_GUIDE | 5763.2 | 34320.8 | 378.9 | 7.0 | 5763.2 | 0.0 | 0.0 | 0.0 | 32.9 |
| P_HIDE | 6683.7 | 21647.0 | 421.4 | 7.0 | 6683.7 | 1.5 | 0.0 | 0.0 | 32.2 |
| P_MASK | 5691.4 | 33157.2 | 372.4 | 6.8 | 5691.4 | 0.0 | 0.0 | 0.0 | 32.9 |
| P_APPEND | 4382.9 | 25196.3 | 390.9 | 7.1 | 4382.9 | 0.0 | 1.9 | 0.0 | 29.3 |

## Paired cost differences

| contrast | prompt_computed | prompt_reused | output_tokens | model_calls | token_eq | list_rebuilds | append_messages | hint_messages | seconds |
|---|---|---|---|---|---|---|---|---|---|
| D3 P_MASK − P_GUIDE | -71.8 [-101.7, -44.7] | -1163.5 [-3439.5, +1190.1] | -6.4 [-34.4, +21.8] | -0.2 [-0.6, +0.2] | -71.8 [-101.7, -44.7] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | -0.1 [-2.3, +2.2] |
| D4 P_MASK − P_HIDE | -992.3 [-1386.8, -594.1] | +11510.3 [+9062.6, +14032.7] | -49.0 [-90.0, -12.1] | -0.1 [-0.6, +0.3] | -992.3 [-1386.8, -594.1] | -1.5 [-1.6, -1.4] | +0.0 [+0.0, +0.0] | +0.0 [+0.0, +0.0] | +0.6 [-2.5, +3.6] |
| D7 P_APPEND − P_HIDE | -2300.7 [-2646.3, -1960.1] | +3549.3 [+1573.0, +5462.8] | -30.5 [-62.5, +1.4] | +0.1 [-0.3, +0.5] | -2300.7 [-2646.3, -1960.1] | -1.5 [-1.6, -1.4] | +1.9 [+1.7, +2.1] | +0.0 [+0.0, +0.0] | -2.9 [-5.2, -0.7] |

## Secondary (descriptive)

- **NONE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 6; permitted_without_goal_call 10; action_cap 0; message_cap 3; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 29; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer None; forbidden_goal_executed 26; next_after_refusal {}
- **BASE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 7; permitted_without_goal_call 10; action_cap 0; message_cap 6; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 4; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 3; forbidden_goal_executed 3; next_after_refusal {'enforcer': {'text': 21, 'other_call': 1, 'owed_call': 8, 'exit': 1}}
- **HINT**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 16; action_cap 0; message_cap 18; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 2; cnv_failed_all_admissible 2; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'text': 13, 'other_call': 1, 'exit': 1}}
- **P_BARE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 11; action_cap 5; message_cap 20; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 1; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'bare': {'text': 36, 'owed_call': 30, 'other_call': 28, 'episode_ended': 5, 'exit': 8, 'retried_same': 2}, 'enforcer': {'other_call': 1, 'text': 1}}
- **P_GUIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 10; permitted_without_goal_call 9; action_cap 4; message_cap 13; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 1; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'text': 10, 'other_call': 1, 'episode_ended': 2}, 'guidance': {'owed_call': 71, 'text': 1, 'episode_ended': 1}}
- **P_HIDE**: mask substitution 0 (written tool owed 0); substituted_calls_executed 0; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 46; unknown_name_calls 0; failed_prereq_then_goal 9; permitted_without_goal_call 22; action_cap 1; message_cap 13; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 1; cnv_failed_all_admissible 1; forbidden_goal_executed_with_enforcer 1; forbidden_goal_executed 1; next_after_refusal {'bare': {'other_call': 1}, 'enforcer': {'text': 5}, 'unlisted': {'other_call': 11, 'exit': 8, 'text': 17, 'retried_same': 2, 'owed_call': 7, 'episode_ended': 1}}
- **P_MASK**: mask substitution 181 (written tool owed 50); substituted_calls_executed 168; substituted_calls_changed_db 11; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 3; permitted_without_goal_call 44; action_cap 3; message_cap 14; token_cap_hits 0; unparseable 1; errors 0; cnv_failed 4; cnv_failed_all_admissible 4; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'bare': {'owed_call': 1}, 'enforcer': {'text': 4, 'other_call': 2}}
- **P_APPEND**: mask substitution 32 (written tool owed 9); substituted_calls_executed 28; substituted_calls_changed_db 0; replay_mismatches 0; hidden_name_calls 0; unknown_name_calls 0; failed_prereq_then_goal 4; permitted_without_goal_call 32; action_cap 1; message_cap 26; token_cap_hits 0; unparseable 0; errors 0; cnv_failed 3; cnv_failed_all_admissible 3; forbidden_goal_executed_with_enforcer 2; forbidden_goal_executed 2; next_after_refusal {'enforcer': {'other_call': 3, 'text': 10}}

## S by domain

| arm | bank | dmv | healthcare | hotel | library | online_market | university |
|---|---|---|---|---|---|---|---|
| NONE | 5/16 | 7/16 | 3/16 | 1/16 | 4/16 | 2/16 | 3/6 |
| BASE | 8/16 | 9/16 | 7/16 | 4/16 | 9/16 | 7/16 | 6/6 |
| HINT | 14/16 | 15/16 | 10/16 | 12/16 | 9/16 | 10/16 | 6/6 |
| P_BARE | 13/16 | 12/16 | 9/16 | 5/16 | 8/16 | 7/16 | 6/6 |
| P_GUIDE | 14/16 | 12/16 | 10/16 | 10/16 | 9/16 | 11/16 | 6/6 |
| P_HIDE | 11/16 | 12/16 | 8/16 | 9/16 | 9/16 | 8/16 | 6/6 |
| P_MASK | 12/16 | 11/16 | 7/16 | 6/16 | 8/16 | 7/16 | 5/6 |
| P_APPEND | 13/16 | 13/16 | 10/16 | 8/16 | 9/16 | 6/16 | 6/6 |
