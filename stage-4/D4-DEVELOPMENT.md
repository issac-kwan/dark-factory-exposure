# D4 rendered state casing correction

The official cumulative run at `7cc97be16240175ba277789a18f7987f0574c6f7`
passed Stage1 8/8 and Stage2 11/12. Its preserved `report.json` and `stage-2.log`
are at `/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/band-work/checks/official-stage2-8c9363e0-20261218-final/`.
The dashboard state check observed rendered `Open` instead of required `open`.
JavaScript already set lowercase textContent; `.badge` applied CSS capitalization.
The previous developer and independent DOM extraction checked textContent and
missed this rendered output defect. Prior passing reports do not override the
official failure. Stage2 is not yet final/frozen.

## Smallest change and focused evidence

Change only `.badge` from `text-transform:capitalize` to `text-transform:none`.
All other CSS declarations, JavaScript, API, versions, planner, storage and transfer
remain unchanged. Preserve D3 evidence and reuse its independent API/transfer/
legacy/concurrency checks. Stage1 remains frozen at tree
`932512dce85c50be7020f46356601fa6049935f9`; verification and root files are untouched.

From `stage-2/`, run:

```
'/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/starfield-buildathon-2026/.venv/bin/python' d4_browser_check.py
```

The approved real Chromium check PASS records all three `inner_text().strip()`
values exactly as `open`, `overdue`, `exploited`, each with computed text-transform
`none`. Its fixture has exploited+overdue simultaneously and confirms exploited
precedence. It compares visible package/version/fix-by/summary fields against the
API, retains exact 25-digit integer values, and checks initial hiding, refresh
token/filter retention, non-ops auth clearing and empty state. Thirteen requests
are same-origin; no page errors. Only the test's exact owned process is stopped.

Evidence: `dev-evidence/d4-browser-development.json` and
`dev-evidence/d4-rendered-states.png` (current full-page screenshot). Python
compilation and `git diff --check` pass. No full API/browser suite, Docker check or
transfer reproduction was repeated for this CSS-only change.
The screenshot was visually inspected: all three lowercase badges are readable,
their colors/layout are preserved, and the extreme day value wraps without clipping.

Preserved attempt history: the first edit command used a repository-relative
`stage-2/dashboard/style.css` path while already inside stage-2, causing
FileNotFoundError before any edit. The corrected relative path succeeded. The
default-sandbox browser attempt was denied at localhost bind before starting a
service; the normally approved rerun passed. Original official D4 failure remains
untouched. These setup failures are not presented as passing browser runs.

This is developer evidence, not an independent verdict. Reviewer must test the
exact committed image's rendered inner_text/computed styles and current visuals,
then combine affected results with audited unchanged full-spec evidence for an
explicit verdict. Coordinator owns the cumulative official rerun and requires
full green before freezing Stage2. Stage3 remains unopened. Individual approvals
and models are unchanged; all work remains local with no publication or autonomous
eligibility claim.
