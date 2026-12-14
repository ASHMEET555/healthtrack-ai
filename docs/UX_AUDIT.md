# HealthTrack AI — UX Audit (`ux-polish`)

**Baseline Audit Date:** 2026-12-14  
**Evaluated Against Checklist:** `labels`, `error placement`, `empty state`, `results explanation`, `disclaimer visibility`, `save button and note`, `keyboard flow`, `contrast`, `phone width`, `consistency`

---

## Baseline Audit by Screenshot (Before Changes)

### 1. Empty Form (`docs/screenshots/01-empty-form.png`)
- **Labels:** `<legend>Select symptoms</legend>` sits awkwardly inside the thin fieldset border; textarea label mixes label copy and example hint (`Or type symptom names (example: stuffy nose, sneezing, itchy eyes):`) instead of pairing a concise label with an `aria-describedby` helper line.
- **Error placement:** N/A on clean GET (no error box rendered).
- **Empty state:** Missing an intro line under `Check your symptoms` explaining what to enter and what the educational tool returns.
- **Results explanation:** N/A on form view.
- **Disclaimer visibility:** Medical disclaimer sits outside the main card in small muted footer text (`0.9rem`, `#475569`), reducing prominence.
- **Save button and note:** N/A on form view.
- **Keyboard flow:** No "Skip to main content" link; tab order works across checkboxes, textarea, and submit button, though checkbox rows lack hover/focus container highlight.
- **Contrast:** Primary text (`#0f172a` on `#ffffff`) passes AAA, but muted footer disclaimer (`#475569` on `#f8fafc`) is visually secondary.
- **Phone width:** No horizontal overflow at `375px`, but checkbox label rows have only `0.25rem` vertical padding (~28px height, below comfortable 40–44px touch targets).
- **Consistency:** `<header>` has `max-width: 760px` with a white background and bottom border that stops abruptly at 760px against the `#f8fafc` body background; stylesheet is named `static/style.css` with 12 ad-hoc color variables and unscaled spacing values instead of one `static/styles.css` with 2–3 colors and a spacing scale.

### 2. Empty-Submit Error (`docs/screenshots/02-empty-submit-error.png`)
- **Labels:** Same mixed textarea label/hint issue as `01-empty-form.png`.
- **Error placement:** Alert appears above the form under `Check your symptoms` with exact text `Please enter at least one symptom`, but is not linked to the form controls via `aria-describedby` and lacks a link/focus jump to the first input.
- **Empty state:** Missing form intro line; unchecked state preserved properly.
- **Results explanation:** N/A (no stale results shown).
- **Disclaimer visibility:** Footer disclaimer remains muted outside the main card.
- **Save button and note:** N/A (correctly hidden on error).
- **Keyboard flow:** Error summary has `tabindex="-1"` and `role="alert"`, but does not receive keyboard focus on error page load and lacks a skip link.
- **Contrast:** Red border (`#b91c1c`) with `#0f172a` text on `#fef2f2` passes WCAG AA/AAA, though error prefix relies on bolding + color without an explicit text label (`Error:`) separate from the required standalone string.
- **Phone width:** Checkbox touch targets remain cramped on `375px` width; submit button is not full-width on narrow screens.
- **Consistency:** Same 760px clipped header bar and unscaled spacing as `01-empty-form.png`.

### 3. Unable-to-Predict Error (`docs/screenshots/03-unable-to-predict-error.png`)
- **Labels:** Same mixed textarea label/hint issue.
- **Error placement:** Displays exact `Unable to predict conditions at this time` above the form and preserves `xyzzy` in the textarea, but repeats the same generic hint as empty submit without noting that unrecognized terms or unavailable model inference prevent prediction.
- **Empty state:** Preserves user input cleanly for editing.
- **Results explanation:** N/A (no stale results shown).
- **Disclaimer visibility:** Muted footer disclaimer only.
- **Save button and note:** N/A (correctly absent).
- **Keyboard flow:** Same missing skip link and missing auto-focus / input jump on error summary.
- **Contrast:** Error alert contrast passes AA/AAA; footer disclaimer looks low-emphasis.
- **Phone width:** Cramped checkbox row height on mobile viewports.
- **Consistency:** Shares `form.html` layout on `422` and `503` (verified), but inherits the clipped header and ad-hoc spacing tokens.

### 4. Results Page (`docs/screenshots/04-results-page.png`)
- **Labels:** Displays `Recognized symptoms: Congestion, Itchy eyes, Sneezing` and `Model confidence: 99.4%` clearly, but ordered list numbers (`1.`, `2.`, `3.`) render outside the `.result-item` card border and misalign vertically.
- **Error placement:** N/A.
- **Empty state:** N/A.
- **Results explanation:** Score explanation (`Model confidence shows how this model divided its score...`) appears as a loose paragraph with **no `"How to read this result"` heading or structured callout block**.
- **Disclaimer visibility:** Disclaimer is relegated to muted gray footer text instead of also being clearly visible within the results reading flow.
- **Save button and note:** `<small>` download note sits above the buttons in tiny type rather than paired cleanly with `Save results`, and clicking `Save results` gives no visible inline status feedback (`Saved healthtrack-results.json`).
- **Keyboard flow:** Missing skip link; buttons have `:focus-visible`, though `.btn-secondary` uses a custom hardcoded `#334155` background outside a 2–3 color palette.
- **Contrast:** Good text contrast inside cards; `<small>` note and footer disclaimer are visually weak.
- **Phone width:** Action buttons wrap on narrow viewports instead of stacking cleanly at full width on phone screens (`<= 480px`).
- **Consistency:** Numbered `<ol>` markers outside bordered cards break visual alignment compared to the clean form fieldset.

### 5. Emergency Page (`docs/screenshots/05-emergency-page.png`)
- **Labels:** N/A (no inputs, rankings, or scores shown).
- **Error placement:** Urgent callout placed prominently at top of `<main>`.
- **Empty state:** N/A.
- **Results explanation:** Correctly suppresses all rankings and explanations (`Condition ranking is disabled when emergency symptoms are entered.`).
- **Disclaimer visibility:** Muted footer disclaimer outside main card.
- **Save button and note:** Correctly suppressed on emergency view.
- **Keyboard flow:** Missing skip link; `Start a new check` button is keyboard reachable.
- **Contrast:** High contrast text inside alert box, but stacks the amber header `Emergency notice` directly above the red emergency box (visual clutter) and uses `Urgent medical attention may be needed` instead of a direct emergency heading (`Emergency: call your local emergency number now`).
- **Phone width:** `Start a new check` button does not expand cleanly on phone width.
- **Consistency:** Duplicate emergency callouts (header banner + main alert) feel repetitive on the emergency screen.

### 6. 413 Payload-Too-Large Page (`docs/screenshots/06-413-page.png`)
- **Labels:** Uses `form.html`, so form labels appear, though textarea hint does not mention the `500`-character / `32`-symptom limit.
- **Error placement:** Displays exact `Please shorten your symptom list` above the form, but shows the generic empty-input helper sentence instead of guidance about input length limits.
- **Empty state:** Renders empty form ready for a shorter submission.
- **Results explanation:** N/A.
- **Disclaimer visibility:** Muted footer disclaimer outside main card.
- **Save button and note:** Correctly absent.
- **Keyboard flow:** Same missing skip link and error summary focus polish.
- **Contrast:** Error alert passes AA/AAA; footer disclaimer muted.
- **Phone width:** Same cramped checkbox touch height on `375px` width.
- **Consistency:** Uses the same `base.html` + `form.html` layout as the rest of the app (good), but needs the unified `static/styles.css` palette, spacing scale, and full-width header bar.
