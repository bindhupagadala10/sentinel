# Roadmap
1. **Prompt injection** — v0.1 lab + guard (done). Next: deny-by-default sinks, stricter internal-recipient handling, better confidentiality tracking (see docs/LIMITATIONS.md), approval flow.
2. Excessive agency and user-intent violations.
3. MCP and integration security.
4. Data leakage and information-flow security.
5. Adversarial testing and evaluation integrity.

Target shape: **Scan** (find risky tools/flows), **Guard** (runtime middleware), **Test** (attack suites),
**Verify** (policy/eval checks). `sentinel.guard` stays framework-agnostic so later modules reuse it.
