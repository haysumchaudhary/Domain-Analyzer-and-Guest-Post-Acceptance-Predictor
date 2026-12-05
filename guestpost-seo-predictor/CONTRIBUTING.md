# Contributing to GuestPostIQ

Follows the collaborative GitHub Flow defined in AI-101L Laboratory 13:

1. **Branch naming:** Use `feat/<slug>`, `fix/<slug>`, `docs/<slug>`, or `chore/<slug>`.
2. **Commits:** Imperative subject under 72 characters (`feat(api): add /drift PSI endpoint`). Keep one concern per commit.
3. **Contract consistency:** Any change to `api/app/schemas.py` must update `web/lib/types.ts` in the same pull request.
4. **Leak-free ML rule:** Never fit scalers, TF-IDF vectorizers, or encoders outside `sklearn.pipeline.Pipeline` on the training partition.
5. **Definition of Done:** `pytest api/tests -v` passes, `cd web && npm run lint && npm run build` passes, and at least one peer review approves before squash-merging into `main`.
