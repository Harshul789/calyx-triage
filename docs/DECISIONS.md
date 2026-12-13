# Implementation decisions

## Phase 0

- Kept the existing application history and put platform code alongside the sandbox. The sandbox keeps its separate runtime Git repository.
- Used one Gemini adapter with native function declarations and disabled SDK tool execution. Fake and replay calls make no model requests. Recording is explicit and stays in the ignored runtime directory.
- Reserved spend with a SQLite write transaction before each billable request. Settled estimates use the served model and reported token counts, including thinking. Calls with missing usage or ambiguous transport failures retain their reservation.
- Used Google's published Standard rates for the served Flash version, with a conservative configured fallback for an unknown model behind the alias. Costs are estimates, including for keys on the free tier. [Gemini pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash)
