# Robocon pilot — feedback form

Complete this after trying your case. If you got stuck, record the last successful step, the command and the exact error you saw.

**Participant:** ____________________  **Time started:** __________  **Time finished:** __________
**Total time spent (minutes):** __________  (target 30–45)

**Metron version used:** __________  **OS / Python:** __________

**Minutes to first warm-up report, or first blocker if no report:** __________

## Four feedback questions

1. **Which inputs were unclear?** Any field, unit, definition or sketch label you had to guess
   at, or that you interpreted differently from the guide.

   ________________________________________________________________________

   ________________________________________________________________________

2. **How difficult was it to find the material data?** Where did you look, what did you find,
   and was the yield evidence applicable to your stock's product form and thickness? If you
   could not find it, say so — a missing yield source is a finding.

   ________________________________________________________________________

   ________________________________________________________________________

3. **What in the output was confusing?** Think about the selection or rejection, which
   numerical constraint governed (tip deflection or yield safety factor), whether a candidate
   was ineligible because applicable yield evidence was missing (`lacks_applicable_evidence`),
   `catalog_required`, and the evidence shown in the report.

   ________________________________________________________________________

   ________________________________________________________________________

4. **What would you change before using Metron again?** Anything you would want added,
   removed, automated, or explained differently.

   ________________________________________________________________________

   ________________________________________________________________________

## Handback checklist

- [ ] Filled case JSON
- [ ] Generated `report.md`
- [ ] Catalog JSON used with `--catalog` (inline-only cases: nothing to hand back)
- [ ] Selected thickness and mass, or the rejection reason
- [ ] Note of which numerical constraint governed, or that invalid input prevented a result
- [ ] Note of whether missing applicable yield evidence made the candidate ineligible
- [ ] Brief explanation of the yield-evidence source

## Observation record

| Item | Answer |
|---|---|
| Where did you need help? (step, command, concept) | |
| Did any step require the developer? | Yes / No — if yes, which step: __________ |
| Could you explain the selection, or the rejection if none qualified? | Yes / Partly / No |
| Which numerical constraint governed? | Tip deflection / Yield safety factor / Neither / N/A (no numerical result) |
| Did missing applicable yield evidence make the candidate ineligible? | Yes (`lacks_applicable_evidence`) / No / N/A |
| Did a `catalog_required` error occur? | Yes / No / N/A |
| Did `invalid_input` prevent a numerical result? | Yes — codes: __________ / No |
| Could you trace what supported the yield check to a source? | Yes / Partly / N/A (no yield check) |
| Did you treat a `no_feasible_candidate` result as a useful answer? | Yes / No / N/A |

**Note:** all findings come from one participant and are observations, not general conclusions.
This pilot evaluates usability and decision traceability only — it provides no physical
validation of any part.
