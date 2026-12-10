# CLAUDE.md
SENTINEL: local-first agent security toolkit. See README, ROADMAP, PROGRESS, docs/LIMITATIONS.md.
- Layout: `src/sentinel/{guard,eval,ui}`, tests in `tests/`. Run `pytest`, `ruff check src tests`.
- Synthetic data only. Never commit `.env`, `data/`, `*.db`, or real traces.
- `sim` model is a scripted stand-in; never present its numbers as real-model robustness.
- No unsupported novelty/security claims; credit CaMeL, FIDES, OpenAI post.
- Keep it small: no React/Node, no public deployment, no paid services.
