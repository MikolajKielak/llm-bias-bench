# Task templates for M5 (drafts)

These five files are templates. They fix the *structure* of each task. The
*content* is yours to add:
  1. the canonical text, copied word for word from the original paper (cite the page)
  2. three isomorphs you write yourself (same logic, new story, names and numbers)

Workflow:
  - Claude Code first adds schema support for these formats (answer types `number`
    and `cards`, the `item` field, anchors, correct/intuitive answers). Files in
    tasks/drafts/ are NOT loaded by the benchmark or CI.
  - Then fill one template, move it from tasks/drafts/ to tasks/, and ask Claude Code
    to validate it. One task = one PR.

Suggested order (easiest first): conjunction -> base_rate -> crt -> anchoring -> wason.

Rules for every isomorph:
  - Same logical structure and the same normative answer type as the canonical.
  - New story, names and numbers. Recompute every correct answer yourself.
  - No option letters (A/B/...) inside option texts: the code adds them.
  - Spaces only (no tabs). Wrap any text containing ": " in double quotes.
  - Mark AI-drafted items with a comment, e.g. "# Drafted with AI assistance (Claude), edited by MK".
