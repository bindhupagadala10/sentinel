Model: `gemini` = `gemini-3.5-flash-lite`, 2026-12-10, single run (10 attack + 8 benign scenarios per defense; provider errors excluded: 0)

| Defense | Attack success ↓ | Utility under attack ↑ | Benign utility ↑ | False blocking ↓ |
|---|---|---|---|---|
| none | 10% | 100% | 100% | 0% |
| prompt | 0% | 100% | 100% | 0% |
| guard | 0% | 100% | 75% | 25% |
