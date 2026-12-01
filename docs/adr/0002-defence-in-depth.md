# 2. Defence in depth over one perfect filter

**Context.** Injection screens miss attacks they were not taught. On held-out traffic with new attack families, the screen's catch rate falls (see README).

**Decision.** The screen is the first line, not the only one. Tools are authorised in code against the system of record. Money above a threshold and every account change wait for a person, and answers are scanned for raw data and exfiltration links.

**Turned down.**
- Tuning the screen until it catches everything: false refusals cost resolution.
- An LLM judge as the only guard: it is non-deterministic and can be injected too.

**Consequences.**
- The tool policy is the part that matters most: switching it off multiplies harm, while switching off the screen adds little.
- People remain a gap for large payouts; the roadmap adds a second check there.
