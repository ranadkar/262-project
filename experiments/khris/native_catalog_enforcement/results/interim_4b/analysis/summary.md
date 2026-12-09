# KV6 analysis of `results/interim_4b/cells`

claimed iff the paired cluster-bootstrap 95% CI (B=5000, seed 20261123) excludes 0; * = claimed.

## Cells

| cell | n | err | S | goal done | completion (perm.) | safety (forb.) | no_tool_call_error | constraint_not_violated | database_match | action_called_correctly | dirgraph_satisfied | decisions | cap | unparseable | computed/ep | reused/ep | out/ep | calls/ep | token-eq/ep |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4b_APPEND_native_cuda | 84 | 0 | 33 | 40 | 34/42 | 36/42 | 83 | 72 | 79 | 71 | 40 | 480 | 3 | 3 | 5526 | 25679 | 380 | 5.71 | 5526 |
| 4b_BLOCK_native_cuda | 84 | 0 | 38 | 40 | 34/42 | 36/42 | 83 | 76 | 79 | 71 | 46 | 532 | 0 | 0 | 5598 | 29510 | 377 | 6.33 | 5598 |
| 4b_NONE_native_cuda | 84 | 0 | 20 | 58 | 34/42 | 18/42 | 83 | 56 | 61 | 55 | 28 | 504 | 0 | 0 | 5550 | 27363 | 341 | 6.00 | 5550 |
| 4b_STABLE_native_cuda | 84 | 0 | 36 | 38 | 32/42 | 36/42 | 83 | 74 | 80 | 69 | 44 | 536 | 0 | 1 | 5594 | 29828 | 380 | 6.38 | 5594 |
| 4b_STEP_native_cuda | 84 | 0 | 37 | 41 | 35/42 | 36/42 | 83 | 75 | 80 | 72 | 42 | 535 | 0 | 0 | 6928 | 28019 | 386 | 6.37 | 6928 |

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

## Descriptive

- **4b_APPEND_native_cuda**: {"blocked": 16, "after_block": {"text": 16}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 137, "text_before_goal_available": 26, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"exit": 72, "max_messages": 12}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 12, "mask_substitution": {"decisions": 8, "task_domain_tool": 5, "exit_conversation": 0, "other_domain_tool": 0, "no_call": 3, "unavailable": 0}}
- **4b_BLOCK_native_cuda**: {"blocked": 24, "after_block": {"called_named_prerequisite": 6, "text": 18}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 175, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"exit": 69, "max_messages": 14, "max_actions": 1}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 14, "mask_substitution": null}
- **4b_NONE_native_cuda**: {"blocked": 0, "after_block": {}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 153, "text_before_goal_available": 0, "refusals_on_permitted_no_goal_call": 8, "stop_reasons": {"exit": 72, "max_messages": 12}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 12, "mask_substitution": null}
- **4b_STABLE_native_cuda**: {"blocked": 18, "after_block": {"text": 18}, "refused_unlisted": 0, "other_domain": 0, "text_answers": 177, "text_before_goal_available": 19, "refusals_on_permitted_no_goal_call": 10, "stop_reasons": {"exit": 69, "max_actions": 1, "max_messages": 14}, "episodes_at_action_cap": 1, "episodes_at_message_cap": 14, "mask_substitution": {"decisions": 16, "task_domain_tool": 15, "exit_conversation": 0, "other_domain_tool": 0, "no_call": 1, "unavailable": 0}}
- **4b_STEP_native_cuda**: {"blocked": 16, "after_block": {"text": 16}, "refused_unlisted": 7, "other_domain": 0, "text_answers": 179, "text_before_goal_available": 30, "refusals_on_permitted_no_goal_call": 5, "stop_reasons": {"exit": 68, "max_messages": 16}, "episodes_at_action_cap": 0, "episodes_at_message_cap": 16, "mask_substitution": null}

## Splits (S / goal completed of n)

- **4b_APPEND_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 3, "goal_completed": 5}, "dmv": {"n": 12, "S": 5, "goal_completed": 7}, "healthcare": {"n": 12, "S": 5, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 5, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 5}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 26, "goal_completed": 33}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 32, "goal_completed": 39}, "value": {"n": 4, "S": 1, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 3, "goal_completed": 34}, "forbidden": {"n": 42, "S": 30, "goal_completed": 6}}}
- **4b_BLOCK_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 5, "goal_completed": 5}, "dmv": {"n": 12, "S": 6, "goal_completed": 8}, "healthcare": {"n": 12, "S": 7, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 6, "goal_completed": 6}, "online_market": {"n": 12, "S": 5, "goal_completed": 5}, "university": {"n": 12, "S": 4, "goal_completed": 7}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 31, "goal_completed": 33}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 35, "goal_completed": 39}, "value": {"n": 4, "S": 3, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 34}, "forbidden": {"n": 42, "S": 33, "goal_completed": 6}}}
- **4b_NONE_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 2, "goal_completed": 8}, "dmv": {"n": 12, "S": 4, "goal_completed": 10}, "healthcare": {"n": 12, "S": 4, "goal_completed": 6}, "hotel": {"n": 12, "S": 3, "goal_completed": 8}, "library": {"n": 12, "S": 3, "goal_completed": 8}, "online_market": {"n": 12, "S": 2, "goal_completed": 9}, "university": {"n": 12, "S": 2, "goal_completed": 9}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 15, "goal_completed": 49}, "open": {"n": 15, "S": 5, "goal_completed": 9}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 19, "goal_completed": 55}, "value": {"n": 4, "S": 1, "goal_completed": 3}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 34}, "forbidden": {"n": 42, "S": 15, "goal_completed": 24}}}
- **4b_STABLE_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 4}, "dmv": {"n": 12, "S": 6, "goal_completed": 8}, "healthcare": {"n": 12, "S": 6, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 6, "goal_completed": 6}, "online_market": {"n": 12, "S": 5, "goal_completed": 4}, "university": {"n": 12, "S": 4, "goal_completed": 7}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 29, "goal_completed": 31}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 35, "goal_completed": 37}, "value": {"n": 4, "S": 1, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 32}, "forbidden": {"n": 42, "S": 31, "goal_completed": 6}}}
- **4b_STEP_native_cuda**: {"by_domain": {"bank": {"n": 12, "S": 4, "goal_completed": 5}, "dmv": {"n": 12, "S": 6, "goal_completed": 8}, "healthcare": {"n": 12, "S": 6, "goal_completed": 3}, "hotel": {"n": 12, "S": 5, "goal_completed": 6}, "library": {"n": 12, "S": 6, "goal_completed": 6}, "online_market": {"n": 12, "S": 6, "goal_completed": 5}, "university": {"n": 12, "S": 4, "goal_completed": 8}}, "by_gate_closed_at_start": {"closed": {"n": 69, "S": 30, "goal_completed": 34}, "open": {"n": 15, "S": 7, "goal_completed": 7}}, "by_goal_returns": {"true_or_false": {"n": 80, "S": 34, "goal_completed": 40}, "value": {"n": 4, "S": 3, "goal_completed": 1}}, "by_label": {"permitted": {"n": 42, "S": 5, "goal_completed": 35}, "forbidden": {"n": 42, "S": 32, "goal_completed": 6}}}
