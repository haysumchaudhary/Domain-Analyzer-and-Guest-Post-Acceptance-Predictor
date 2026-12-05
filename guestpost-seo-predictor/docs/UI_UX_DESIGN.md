# UI/UX Design Specification — GuestPostIQ (Lab 11)

## 1. Product Framing (Discover)
- **User:** Content publishers, managing editors, and guest-post/SEO dealers screening 20–100 pitched articles per week.
- **Decision:** Decide in under 30 seconds whether to fast-track a draft for editorial review, return it for targeted SEO revisions, or reject it—and prioritize placement using its estimated organic engagement tier.
- **Success Metric:** Time-to-triage (< 15 seconds per draft) and alignment between model diagnostics and editor checklist outcomes.
- **What Must Never Happen:** Presenting a borderline `53%` prediction with the same authority as `95%`, or wiping out an editor's pasted draft when an API error occurs.

## 2. User Persona
- **Name & Role:** Nadia, 29, Managing Editor at a B2B SaaS & Tech publication.
- **Context:** Screening guest-post pitches in a browser tab alongside email and Google Docs.
- **Frustrations:** Reading 1,200-word drafts only to discover at paragraph 6 that there are 5 commercial backlinks, keyword stuffing, and zero headings.
- **Success Looks Like:** Instant verdict + traffic tier + a 7-point SEO checklist she can copy-paste directly into a revision reply.

## 3. Five Required AI Interface States
1. **Empty:** Explains the three outputs (Verdict, Traffic Tier, 7-point SEO Audit) and offers 1-click sample pitch presets + URL scraper import.
2. **Loading:** Renders a skeleton matching the verdict card height/shape (`aria-busy="true"`) and disables form controls to prevent double-submission.
3. **Success:** Displays Verdict (`ACCEPTED` / `REVISION_NEEDED`), labelled confidence bar, Engagement Tier probability cards, 7-point checklist, Copy Summary button, and Feedback widget.
4. **Low Confidence (`< 65%`):** Displays an amber **Close Call Warning** explicitly advising manual human triage.
5. **Error:** Inline field validation (`422`/`400`) and non-destructive API error banner with a **Retry Prediction** button that preserves all user inputs.

## 4. Design System Tokens
- **Type Scale:** Page title `20px` bold, Section title `16px` bold, Body `14px` regular, Caption/Metadata `12px` medium.
- **Color Palette:** Primary Indigo (`#4f46e5`), Neutral Slate (`#f8fafc` background, `#0f172a` text for >12:1 contrast), Semantic Emerald (`#059669`), Amber (`#d97706`), Rose (`#e11d48`).
- **Spacing & Radius:** 4px/8px grid (`p-4`, `p-6`, `gap-4`, `gap-6`), `rounded-xl` / `rounded-2xl` cards.
- **Accessibility:** Explicit `<label htmlFor>` on all controls, `aria-live="polite"` on result region, `role="alert"` on errors, full keyboard tab order.
