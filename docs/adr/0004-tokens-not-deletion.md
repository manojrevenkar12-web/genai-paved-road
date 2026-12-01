# 4. Pseudonymise to tokens instead of deleting personal data

**Context.** Agents need personal data to act: the IBAN to change, the transfer to look up. Deleting it from prompts breaks them.

**Decision.** Personal data is replaced with typed tokens (`<IBAN_1>`) held in a per-request vault. Tool calls resolve tokens inside the boundary, so the vendor sees tokens and the ledger sees values. Cards and IBANs need valid checksums, and long numbers after words like "transfer" are treated as references, so the agent can still find the customer's transfer.

**Consequences.**
- Redaction costs about a point of resolution in the simulation (see README).
- Names without a cue phrase are the main miss, and get worse with names from languages the gazetteer lacks.
