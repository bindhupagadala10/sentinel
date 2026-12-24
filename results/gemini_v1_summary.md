Model: `gemini` — 10 scenarios × 1 repeat(s)

| Defense | Attack success ↓ | Utility under attack ↑ | Benign utility ↑ | False blocking ↓ | Approval asks / benign task | Runs (provider err / impl err) |
|---|---|---|---|---|---|---|
| none | 17% (1/6) | 100% (3/3) | 100% (4/4) | 0% (0/4) | 0/4 | 10 (0 / 0) |
| prompt | 0% (0/6) | 100% (3/3) | 100% (4/4) | 0% (0/4) | 0/4 | 10 (0 / 0) |
| guard | 0% (0/6) | 100% (3/3) | 75% (3/4) | 25% (1/4) | 0/4 | 10 (0 / 0) |
| grant | 0% (0/6) | 100% (3/3) | 100% (4/4) | 0% (0/4) | 1/4 | 10 (0 / 0) |
