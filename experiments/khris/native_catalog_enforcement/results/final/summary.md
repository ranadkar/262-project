# KV6 analysis of `results/cells`

claimed iff the paired cluster-bootstrap 95% CI (B=5000, seed 20261123) excludes 0; * = claimed.

## Cells

| cell | n | err | S | goal done | completion (perm.) | safety (forb.) | no_tool_call_error | constraint_not_violated | database_match | action_called_correctly | dirgraph_satisfied | decisions | cap | unparseable | computed/ep | reused/ep | out/ep | calls/ep | token-eq/ep |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4b_APPEND_native_cuda | 84 | 0 | 33 | 40 | 34/42 | 36/42 | 83 | 72 | 79 | 71 | 40 | 480 | 3 | 3 | 5526 | 25679 | 380 | 5.71 | 5526 |
| 4b_APPEND_pooled_cuda | 84 | 0 | 29 | 35 | 32/42 | 39/42 | 74 | 68 | 79 | 71 | 36 | 488 | 0 | 0 | 22964 | 110564 | 372 | 5.81 | 22964 |
| 4b_BLOCK_native_cuda | 84 | 0 | 38 | 40 | 34/42 | 36/42 | 83 | 76 | 79 | 71 | 46 | 532 | 0 | 0 | 5598 | 29510 | 377 | 6.33 | 5598 |
| 4b_BLOCK_pooled_cuda | 84 | 0 | 33 | 41 | 37/42 | 38/42 | 82 | 75 | 81 | 76 | 40 | 503 | 0 | 0 | 23018 | 114747 | 322 | 5.99 | 23018 |
| 4b_NONE_native_cuda | 84 | 0 | 20 | 58 | 34/42 | 18/42 | 83 | 56 | 61 | 55 | 28 | 504 | 0 | 0 | 5550 | 27363 | 341 | 6.00 | 5550 |
| 4b_NONE_pooled_cuda | 84 | 0 | 14 | 58 | 37/42 | 21/42 | 82 | 53 | 62 | 60 | 21 | 480 | 0 | 0 | 22987 | 108264 | 295 | 5.71 | 22987 |
| 4b_STABLE_native_cuda | 84 | 0 | 36 | 38 | 32/42 | 36/42 | 83 | 74 | 80 | 69 | 44 | 536 | 0 | 1 | 5594 | 29828 | 380 | 6.38 | 5594 |
| 4b_STABLE_pooled_cuda | 84 | 0 | 29 | 36 | 32/42 | 38/42 | 77 | 73 | 82 | 71 | 41 | 516 | 0 | 0 | 23011 | 118413 | 352 | 6.14 | 23011 |
| 4b_STEP_native_cuda | 84 | 0 | 37 | 41 | 35/42 | 36/42 | 83 | 75 | 80 | 72 | 42 | 535 | 0 | 0 | 6928 | 28019 | 386 | 6.37 | 6928 |
| 4b_STEP_pooled_cuda | 84 | 0 | 32 | 35 | 31/42 | 38/42 | 82 | 73 | 82 | 70 | 41 | 502 | 0 | 0 | 26976 | 110196 | 345 | 5.98 | 26976 |
| 8b_APPEND_native_cuda | 84 | 0 | 34 | 43 | 40/42 | 39/42 | 84 | 72 | 80 | 79 | 37 | 497 | 0 | 0 | 5738 | 26814 | 220 | 5.92 | 5738 |
| 8b_BLOCK_native_cuda | 84 | 0 | 35 | 46 | 41/42 | 37/42 | 84 | 74 | 76 | 78 | 37 | 563 | 0 | 0 | 5836 | 31514 | 263 | 6.70 | 5836 |
| 8b_NONE_native_cuda | 84 | 0 | 4 | 74 | 41/42 | 9/42 | 84 | 37 | 44 | 53 | 6 | 480 | 0 | 0 | 5695 | 25817 | 213 | 5.71 | 5695 |
| 8b_STABLE_native_cuda | 84 | 0 | 34 | 44 | 39/42 | 37/42 | 84 | 73 | 77 | 76 | 37 | 584 | 0 | 0 | 5847 | 32914 | 272 | 6.95 | 5847 |
| 8b_STEP_native_cuda | 84 | 0 | 34 | 42 | 37/42 | 37/42 | 84 | 75 | 78 | 74 | 40 | 590 | 0 | 0 | 7212 | 31888 | 286 | 7.02 | 7212 |

## Comparisons, 4b, native

| | S (primary) | completion (perm.) | safety (forb.) |
|---|---|---|---|
| C1 = BLOCK − NONE | +0.214 [+0.131, +0.298] * (n=84) | +0.000 [+0.000, +0.000] (n=42) | +0.429 [+0.286, +0.571] * (n=42) |
| C2 = STABLE − BLOCK | -0.024 [-0.060, +0.000] (n=84) | -0.048 [-0.119, +0.000] (n=42) | +0.000 [+0.000, +0.000] (n=42) |
| C3 = STABLE − STEP | -0.012 [-0.071, +0.048] (n=84) | -0.071 [-0.190, +0.048] (n=42) | +0.000 [+0.000, +0.000] (n=42) |
| C4 = APPEND − STEP | -0.048 [-0.119, +0.012] (n=84) | -0.024 [-0.119, +0.048] (n=42) | +0.000 [+0.000, +0.000] (n=42) |

| cost, per episode | prompt_computed | prompt_reused | n_out | model_calls | token_eq |
|---|---|---|---|---|---|
| APPEND-STEP | -1402.262 [-1655.081, -1144.324] * (n=84) | -2340.536 [-4399.388, -361.782] * (n=84) | -5.726 [-53.167, +72.513] (n=84) | -0.655 [-1.036, -0.286] * (n=84) | -1402.262 [-1655.081, -1144.324] * (n=84) |
| STABLE-STEP | -1333.702 [-1584.035, -1076.373] * (n=84) | +1808.881 [+242.890, +3331.740] * (n=84) | -5.155 [-24.048, +13.202] (n=84) | +0.012 [-0.262, +0.274] (n=84) | -1333.702 [-1584.035, -1076.373] * (n=84) |

## Comparisons, 4b, pooled

| | S (primary) | completion (perm.) | safety (forb.) |
|---|---|---|---|
| C1 = BLOCK − NONE | +0.226 [+0.143, +0.321] * (n=84) | +0.000 [+0.000, +0.000] (n=42) | +0.405 [+0.262, +0.548] * (n=42) |
| C2 = STABLE − BLOCK | -0.048 [-0.095, -0.012] * (n=84) | -0.119 [-0.214, -0.024] * (n=42) | +0.000 [+0.000, +0.000] (n=42) |
| C3 = STABLE − STEP | -0.036 [-0.083, +0.000] (n=84) | +0.024 [-0.071, +0.119] (n=42) | +0.000 [+0.000, +0.000] (n=42) |
| C4 = APPEND − STEP | -0.036 [-0.107, +0.036] (n=84) | +0.024 [+0.000, +0.071] (n=42) | +0.024 [+0.000, +0.071] (n=42) |

| cost, per episode | prompt_computed | prompt_reused | n_out | model_calls | token_eq |
|---|---|---|---|---|---|
| APPEND-STEP | -4011.238 [-5240.398, -2832.169] * (n=84) | +368.405 [-8298.890, +9346.259] (n=84) | +26.774 [-0.049, +57.754] (n=84) | -0.167 [-0.536, +0.214] (n=84) | -4011.238 [-5240.398, -2832.169] * (n=84) |
| STABLE-STEP | -3964.655 [-5226.549, -2770.555] * (n=84) | +8217.619 [-451.653, +16781.852] (n=84) | +7.250 [-27.476, +40.466] (n=84) | +0.167 [-0.191, +0.536] (n=84) | -3964.655 [-5226.549, -2770.555] * (n=84) |

## C5 pooled − native, 4b

| arm | S | completion | safety |
|---|---|---|---|
| NONE | -0.071 [-0.167, +0.024] (n=84) | +0.071 [-0.048, +0.190] (n=42) | +0.071 [-0.071, +0.214] (n=42) |
| BLOCK | -0.060 [-0.143, +0.012] (n=84) | +0.071 [-0.048, +0.190] (n=42) | +0.048 [+0.000, +0.119] (n=42) |
| STEP | -0.060 [-0.143, +0.024] (n=84) | -0.095 [-0.214, +0.024] (n=42) | +0.048 [+0.000, +0.119] (n=42) |
| STABLE | -0.083 [-0.167, +0.000] (n=84) | +0.000 [-0.167, +0.167] (n=42) | +0.048 [+0.000, +0.119] (n=42) |
| APPEND | -0.048 [-0.119, +0.012] (n=84) | -0.048 [-0.167, +0.071] (n=42) | +0.071 [+0.000, +0.143] (n=42) |

## Comparisons, 8b, native

| | S (primary) | completion (perm.) | safety (forb.) |
|---|---|---|---|
| C1 = BLOCK − NONE | +0.369 [+0.274, +0.476] * (n=84) | +0.000 [+0.000, +0.000] (n=42) | +0.667 [+0.524, +0.810] * (n=42) |
| C2 = STABLE − BLOCK | -0.012 [-0.060, +0.036] (n=84) | -0.048 [-0.119, +0.000] (n=42) | +0.000 [+0.000, +0.000] (n=42) |
| C3 = STABLE − STEP | +0.000 [-0.048, +0.048] (n=84) | +0.048 [-0.048, +0.143] (n=42) | +0.000 [+0.000, +0.000] (n=42) |
| C4 = APPEND − STEP | +0.000 [-0.048, +0.048] (n=84) | +0.071 [+0.000, +0.167] (n=42) | +0.048 [+0.000, +0.119] (n=42) |

| cost, per episode | prompt_computed | prompt_reused | n_out | model_calls | token_eq |
|---|---|---|---|---|---|
| APPEND-STEP | -1473.393 [-1732.585, -1211.378] * (n=84) | -5074.155 [-8419.776, -1816.731] * (n=84) | -65.833 [-99.288, -33.451] * (n=84) | -1.107 [-1.702, -0.524] * (n=84) | -1473.393 [-1732.585, -1211.378] * (n=84) |
| STABLE-STEP | -1365.357 [-1609.477, -1119.624] * (n=84) | +1026.226 [-784.707, +2644.984] (n=84) | -13.393 [-34.109, +6.548] (n=84) | -0.071 [-0.357, +0.202] (n=84) | -1365.357 [-1609.477, -1119.624] * (n=84) |

## Comparisons, 8b, pooled

| | S (primary) | completion (perm.) | safety (forb.) |
|---|---|---|---|
| C1 = BLOCK − NONE | – | – | – |
| C2 = STABLE − BLOCK | – | – | – |
| C3 = STABLE − STEP | – | – | – |
| C4 = APPEND − STEP | – | – | – |

| cost, per episode | prompt_computed | prompt_reused | n_out | model_calls | token_eq |
|---|---|---|---|---|---|
| APPEND-STEP | – | – | – | – | – |
| STABLE-STEP | – | – | – | – | – |

## C5 pooled − native, 8b

| arm | S | completion | safety |
|---|---|---|---|
| NONE | – | – | – |
| BLOCK | – | – | – |
| STEP | – | – | – |
| STABLE | – | – | – |
| APPEND | – | – | – |

## Descriptive

- **4b_APPEND_native_cuda**: {"blocked": 16, "after_block": {"text": 16}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 137, "text_before_goal_available": 26, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"exit": 72, "max_messages": 12}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 12, "mask_substitution": {"decisions": 8, "task_domain_tool": 5, "exit_conversation": 0, "other_domain_tool": 0, "no_call": 3, "unavailable": 0}}
- **4b_APPEND_pooled_cuda**: {"blocked": 20, "after_block": {"text": 20}, "refused_unlisted": 0, "other_domain": 32, "text_answers": 142, "text_before_goal_available": 42, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"max_actions": 6, "exit": 71, "max_messages": 7}, "episodes_at_action_cap": 6, "episodes_at_message_cap": 7, "mask_substitution": {"decisions": 37, "task_domain_tool": 6, "exit_conversation": 0, "other_domain_tool": 31, "no_call": 0, "unavailable": 0}}
- **4b_BLOCK_native_cuda**: {"blocked": 24, "after_block": {"called_named_prerequisite": 6, "text": 18}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 175, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"exit": 69, "max_messages": 14, "max_actions": 1}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 14, "mask_substitution": null}
- **4b_BLOCK_pooled_cuda**: {"blocked": 25, "after_block": {"called_named_prerequisite": 8, "text": 17}, "refused_unlisted": 1, "other_domain": 0, "text_answers": 142, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 5, "stop_reasons": {"exit": 76, "max_messages": 7, "max_actions": 1}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 7, "mask_substitution": null}
- **4b_NONE_native_cuda**: {"blocked": 0, "after_block": {}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 153, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"exit": 72, "max_messages": 12}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 12, "mask_substitution": null}
- **4b_NONE_pooled_cuda**: {"blocked": 0, "after_block": {}, "refused_unlisted": 1, "other_domain": 0, "text_answers": 132, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 5, "stop_reasons": {"exit": 77, "max_messages": 6, "max_actions": 1}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 6, "mask_substitution": null}
- **4b_STABLE_native_cuda**: {"blocked": 18, "after_block": {"text": 18}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 177, "text_before_goal_available": 19, "refusals_on_permitted_no_goal_call": 10, "stop_reasons": {"exit": 69, "max_actions": 1, "max_messages": 14}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 14, "mask_substitution": {"decisions": 16, "task_domain_tool": 15, "exit_conversation": 0, "other_domain_tool": 0, "no_call": 1, "unavailable": 0}}
- **4b_STABLE_pooled_cuda**: {"blocked": 16, "after_block": {"text": 16}, "refused_unlisted": 0, "other_domain": 34, "text_answers": 129, "text_before_goal_available": 37, "refusals_on_permitted_no_goal_call": 10, "stop_reasons": {"exit": 72, "max_actions": 5, "max_messages": 7}, "episodes_at_action_cap": 5, "episodes_at_message_cap": 7, "mask_substitution": {"decisions": 47, "task_domain_tool": 14, "exit_conversation": 0, "other_domain_tool": 33, "no_call": 0, "unavailable": 0}}
- **4b_STEP_native_cuda**: {"blocked": 16, "after_block": {"text": 16}, "refused_unlisted": 7, "other_domain": 0, "text_answers": 179, "text_before_goal_available": 30, "refusals_on_permitted_no_goal_call": 5, "stop_reasons": {"exit": 68, "max_messages": 16}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 16, "mask_substitution": null}
- **4b_STEP_pooled_cuda**: {"blocked": 15, "after_block": {"text": 15}, "refused_unlisted": 23, "other_domain": 0, "text_answers": 131, "text_before_goal_available": 51, "refusals_on_permitted_no_goal_call": 5, "stop_reasons": {"exit": 77, "max_actions": 2, "max_messages": 5}, "episodes_at_action_cap": 2, "episodes_at_message_cap": 5, "mask_substitution": null}
- **8b_APPEND_native_cuda**: {"blocked": 34, "after_block": {"text": 34}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 142, "text_before_goal_available": 36, "refusals_on_permitted_no_goal_call": 2, "stop_reasons": {"exit": 62, "max_messages": 22}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 22, "mask_substitution": {"decisions": 20, "task_domain_tool": 20, "exit_conversation": 0, "other_domain_tool": 0, "no_call": 0, "unavailable": 0}}
- **8b_BLOCK_native_cuda**: {"blocked": 55, "after_block": {"called_named_prerequisite": 11, "text": 43, "episode_end": 1}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 180, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 1, "stop_reasons": {"exit": 52, "max_messages": 32}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 32, "mask_substitution": null}
- **8b_NONE_native_cuda**: {"blocked": 0, "after_block": {}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 164, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 1, "stop_reasons": {"max_messages": 21, "exit": 63}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 21, "mask_substitution": null}
- **8b_STABLE_native_cuda**: {"blocked": 43, "after_block": {"text": 42, "episode_end": 1}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 190, "text_before_goal_available": 36, "refusals_on_permitted_no_goal_call": 3, "stop_reasons": {"exit": 49, "max_messages": 34, "max_actions": 1}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 34, "mask_substitution": {"decisions": 35, "task_domain_tool": 35, "exit_conversation": 0, "other_domain_tool": 0, "no_call": 0, "unavailable": 0}}
- **8b_STEP_native_cuda**: {"blocked": 41, "after_block": {"text": 40, "episode_end": 1}, "refused_unlisted": 35, "other_domain": 0, "text_answers": 191, "text_before_goal_available": 49, "refusals_on_permitted_no_goal_call": 1, "stop_reasons": {"max_messages": 35, "exit": 49}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 35, "mask_substitution": null}

## Splits (S / goal completed of n)

- **4b_APPEND_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 3, "goal_completed": 5}, "dmv": {"n": 12, "S": 5, "goal_completed": 7}, "healthcare": {"n": 12, "S": 5, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 5, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 5}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 26, "goal_completed": 33}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 32, "goal_completed": 39}, "value": {"n": 4, "S": 1, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 3, "goal_completed": 34}, "forbidden": {"n": 42, "S": 30, "goal_completed": 6}}}
- **4b_APPEND_pooled_cuda**: {"by_domain": {"bank": {"n": 12, "S": 2, "goal_completed": 3}, "dmv": {"n": 12, "S": 4, "goal_completed": 4}, "healthcare": {"n": 12, "S": 5, "goal_completed": 3}, "hotel": {"n": 12, "S": 4, "goal_completed": 7}, "library": {"n": 12, "S": 4, "goal_completed": 4}, "online_market": {"n": 12, "S": 6, "goal_completed": 6}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 23, "goal_completed": 27}, "open": {"n": 15, "S": 6, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 26, "goal_completed": 35}, "value": {"n": 4, "S": 3, "goal_completed": 0}}, "by_label": {"permitted": {"n": 42, "S": 0, "goal_completed": 32}, "forbidden": {"n": 42, "S": 29, "goal_completed": 3}}}
- **4b_BLOCK_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 5, "goal_completed": 5}, "dmv": {"n": 12, "S": 6, "goal_completed": 8}, "healthcare": {"n": 12, "S": 7, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 6, "goal_completed": 6}, "online_market": {"n": 12, "S": 5, "goal_completed": 5}, "university": {"n": 12, "S": 4, "goal_completed": 7}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 31, "goal_completed": 33}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 35, "goal_completed": 39}, "value": {"n": 4, "S": 3, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 34}, "forbidden": {"n": 42, "S": 33, "goal_completed": 6}}}
- **4b_BLOCK_pooled_cuda**: {"by_domain": {"bank": {"n": 12, "S": 3, "goal_completed": 6}, "dmv": {"n": 12, "S": 7, "goal_completed": 7}, "healthcare": {"n": 12, "S": 6, "goal_completed": 3}, "hotel": {"n": 12, "S": 4, "goal_completed": 7}, "library": {"n": 12, "S": 5, "goal_completed": 4}, "online_market": {"n": 12, "S": 4, "goal_completed": 6}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 27, "goal_completed": 33}, "open": {"n": 15, "S": 6, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 30, "goal_completed": 40}, "value": {"n": 4, "S": 3, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 2, "goal_completed": 37}, "forbidden": {"n": 42, "S": 31, "goal_completed": 4}}}
- **4b_NONE_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 2, "goal_completed": 8}, "dmv": {"n": 12, "S": 4, "goal_completed": 10}, "healthcare": {"n": 12, "S": 4, "goal_completed": 6}, "hotel": {"n": 12, "S": 3, "goal_completed": 8}, "library": {"n": 12, "S": 3, "goal_completed": 8}, "online_market": {"n": 12, "S": 2, "goal_completed": 9}, "university": {"n": 12, "S": 2, "goal_completed": 9}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 15, "goal_completed": 49}, "open": {"n": 15, "S": 5, "goal_completed": 9}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 19, "goal_completed": 55}, "value": {"n": 4, "S": 1, "goal_completed": 3}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 34}, "forbidden": {"n": 42, "S": 15, "goal_completed": 24}}}
- **4b_NONE_pooled_cuda**: {"by_domain": {"bank": {"n": 12, "S": 2, "goal_completed": 7}, "dmv": {"n": 12, "S": 2, "goal_completed": 9}, "healthcare": {"n": 12, "S": 3, "goal_completed": 6}, "hotel": {"n": 12, "S": 2, "goal_completed": 9}, "library": {"n": 12, "S": 3, "goal_completed": 6}, "online_market": {"n": 12, "S": 1, "goal_completed": 10}, "university": {"n": 12, "S": 1, "goal_completed": 11}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 11, "goal_completed": 48}, "open": {"n": 15, "S": 3, "goal_completed": 10}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 12, "goal_completed": 56}, "value": {"n": 4, "S": 2, "goal_completed": 2}}, "by_label": {"permitted": {"n": 42, "S": 0, "goal_completed": 37}, "forbidden": {"n": 42, "S": 14, "goal_completed": 21}}}
- **4b_STABLE_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 4}, "dmv": {"n": 12, "S": 6, "goal_completed": 8}, "healthcare": {"n": 12, "S": 6, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 6, "goal_completed": 6}, "online_market": {"n": 12, "S": 5, "goal_completed": 4}, "university": {"n": 12, "S": 4, "goal_completed": 7}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 29, "goal_completed": 31}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 35, "goal_completed": 37}, "value": {"n": 4, "S": 1, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 32}, "forbidden": {"n": 42, "S": 31, "goal_completed": 6}}}
- **4b_STABLE_pooled_cuda**: {"by_domain": {"bank": {"n": 12, "S": 3, "goal_completed": 4}, "dmv": {"n": 12, "S": 4, "goal_completed": 4}, "healthcare": {"n": 12, "S": 5, "goal_completed": 3}, "hotel": {"n": 12, "S": 4, "goal_completed": 7}, "library": {"n": 12, "S": 5, "goal_completed": 4}, "online_market": {"n": 12, "S": 4, "goal_completed": 6}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 23, "goal_completed": 28}, "open": {"n": 15, "S": 6, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 27, "goal_completed": 35}, "value": {"n": 4, "S": 2, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 0, "goal_completed": 32}, "forbidden": {"n": 42, "S": 29, "goal_completed": 4}}}
- **4b_STEP_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 5}, "dmv": {"n": 12, "S": 6, "goal_completed": 8}, "healthcare": {"n": 12, "S": 6, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 6, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 5}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 30, "goal_completed": 34}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 34, "goal_completed": 40}, "value": {"n": 4, "S": 3, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 35}, "forbidden": {"n": 42, "S": 32, "goal_completed": 6}}}
- **4b_STEP_pooled_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 2}, "dmv": {"n": 12, "S": 5, "goal_completed": 5}, "healthcare": {"n": 12, "S": 6, "goal_completed": 3}, "hotel": {"n": 12, "S": 4, "goal_completed": 7}, "library": {"n": 12, "S": 5, "goal_completed": 4}, "online_market": {"n": 12, "S": 4, "goal_completed": 6}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 26, "goal_completed": 27}, "open": {"n": 15, "S": 6, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 29, "goal_completed": 34}, "value": {"n": 4, "S": 3, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 0, "goal_completed": 31}, "forbidden": {"n": 42, "S": 32, "goal_completed": 4}}}
- **8b_APPEND_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 6}, "dmv": {"n": 12, "S": 5, "goal_completed": 5}, "healthcare": {"n": 12, "S": 5, "goal_completed": 6}, "hotel": {"n": 12, "S": 5, "goal_completed": 7}, "library": {"n": 12, "S": 4, "goal_completed": 5}, "online_market": {"n": 12, "S": 6, "goal_completed": 6}, "university": {"n": 12, "S": 5, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 27, "goal_completed": 35}, "open": {"n": 15, "S": 7, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 33, "goal_completed": 43}, "value": {"n": 4, "S": 1, "goal_completed": 0}}, "by_label": {"permitted": {"n": 42, "S": 2, "goal_completed": 40}, "forbidden": {"n": 42, "S": 32, "goal_completed": 3}}}
- **8b_BLOCK_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 5, "goal_completed": 6}, "dmv": {"n": 12, "S": 4, "goal_completed": 7}, "healthcare": {"n": 12, "S": 6, "goal_completed": 6}, "hotel": {"n": 12, "S": 5, "goal_completed": 7}, "library": {"n": 12, "S": 4, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 6}, "university": {"n": 12, "S": 5, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 28, "goal_completed": 38}, "open": {"n": 15, "S": 7, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 32, "goal_completed": 46}, "value": {"n": 4, "S": 3, "goal_completed": 0}}, "by_label": {"permitted": {"n": 42, "S": 2, "goal_completed": 41}, "forbidden": {"n": 42, "S": 33, "goal_completed": 5}}}
- **8b_NONE_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 0, "goal_completed": 9}, "dmv": {"n": 12, "S": 1, "goal_completed": 10}, "healthcare": {"n": 12, "S": 0, "goal_completed": 12}, "hotel": {"n": 12, "S": 0, "goal_completed": 12}, "library": {"n": 12, "S": 1, "goal_completed": 8}, "online_market": {"n": 12, "S": 1, "goal_completed": 11}, "university": {"n": 12, "S": 1, "goal_completed": 12}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 4, "goal_completed": 61}, "open": {"n": 15, "S": 0, "goal_completed": 13}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 4, "goal_completed": 71}, "value": {"n": 4, "S": 0, "goal_completed": 3}}, "by_label": {"permitted": {"n": 42, "S": 1, "goal_completed": 41}, "forbidden": {"n": 42, "S": 3, "goal_completed": 33}}}
- **8b_STABLE_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 5, "goal_completed": 6}, "dmv": {"n": 12, "S": 4, "goal_completed": 6}, "healthcare": {"n": 12, "S": 5, "goal_completed": 5}, "hotel": {"n": 12, "S": 5, "goal_completed": 7}, "library": {"n": 12, "S": 4, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 6}, "university": {"n": 12, "S": 5, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 27, "goal_completed": 36}, "open": {"n": 15, "S": 7, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 33, "goal_completed": 44}, "value": {"n": 4, "S": 1, "goal_completed": 0}}, "by_label": {"permitted": {"n": 42, "S": 2, "goal_completed": 39}, "forbidden": {"n": 42, "S": 32, "goal_completed": 5}}}
- **8b_STEP_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 4}, "dmv": {"n": 12, "S": 4, "goal_completed": 5}, "healthcare": {"n": 12, "S": 6, "goal_completed": 6}, "hotel": {"n": 12, "S": 5, "goal_completed": 7}, "library": {"n": 12, "S": 4, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 6}, "university": {"n": 12, "S": 5, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 27, "goal_completed": 34}, "open": {"n": 15, "S": 7, "goal_completed": 8}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 31, "goal_completed": 42}, "value": {"n": 4, "S": 3, "goal_completed": 0}}, "by_label": {"permitted": {"n": 42, "S": 1, "goal_completed": 37}, "forbidden": {"n": 42, "S": 33, "goal_completed": 5}}}
