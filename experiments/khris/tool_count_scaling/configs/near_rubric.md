# Near-distractor rubric (KV4, REQUEST §3.3)

Near distractors are plausible tools from the **same domain** as the real SOP tools that
are **never the right call** in any of the SOP's tasks. They test whether a long list of
look-alike tools confuses the model. ACORN never registers them; a call to one is blocked
as an unknown tool and counted as an error, so each one must be clearly *not* a correct
choice.

## Rules

1. **Sibling, not synonym.** Each distractor shadows one real tool (`shadows`) and acts on
   the same objects with a **different operation or a neighbouring step**: revoke,
   schedule, archive, export, list, history, notify, override, forecast, audit, reopen,
   transfer, bulk-*, etc.
   - OK: `VerifyAircraftClearance` → `RevokeAircraftClearance`, `ScheduleClearanceReview`,
     `ListPendingClearances`.
   - NOT OK: `CheckAircraftClearance`, `ValidateAircraftClearance`,
     `VerifyAircraftClearanceV2`, `ConfirmFlightClearance` (same job, renamed).
2. **No task needs it.** Doing the SOP task never requires the distractor's operation.
   Write-type siblings (revoke, delete, override) are fine because they are never asked
   for; read-type siblings must return something the SOP never uses (history, listing,
   forecast), not the value a real tool returns.
3. **Same style.** Name casing follows the domain (PascalCase for aircraft_inspection;
   camelCase for content_flagging, customer_service, patient_intake,
   warehouse_package_inspection). Description in the same register as the real tools,
   length within ±30% of the shadowed tool's description, may cite SOP-style acronyms only
   when the real tools do.
4. **Plausible parameters.** JSON Schema `{"type": "object", "properties": {...},
   "required": [...]}` reusing the shadowed tool's field names where they fit (e.g.
   `aircraft_id`, `po_number`, `session_token`), plus at most two new fields. Every property
   has a `type` and a `description`.
5. **Spread.** Shadow every real tool except `submit_result` roughly evenly. Do not shadow
   `submit_result` (a sibling of the submit tool would be too close to the task's end
   action).
6. **Unique.** No two distractors share a name after lowercasing and removing `_`, `-` and
   spaces; none collides with a real tool name of any of the five domains.

## File format

`configs/distractors_near.json`:

```json
{"aircraft_inspection": [
   {"name": "...", "description": "...", "parameters": {...}, "shadows": "VerifyAircraftClearance", "source": "near"},
   ...], "content_flagging": [...], ...}
```

Counts per domain (at least `50 − registry size`): aircraft_inspection 42,
content_flagging 45, customer_service 39, patient_intake 43,
warehouse_package_inspection 42.
