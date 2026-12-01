# 1. A stateless gateway with async vendor calls

**Context.** Every GenAI call goes through the gateway. Most of the time a request spends there is spent waiting for a vendor, often several seconds, and vendors fail together.

**Decision.** The gateway is stateless apart from a per-process circuit breaker and counters, and it calls vendors with asyncio. Each vendor gets a concurrency cap and a timeout. Vaults live for one request and are never stored. Budgets and chargeback go to a shared store; in this repository they are in memory.

**Turned down.**
- Threads per request: they cost memory while waiting on vendors.
- A stateful session service: it would need sticky routing, and losing a node would lose sessions.
- A queue in front of the gateway: it adds latency to interactive requests. Batch use cases can still use a queue in front of their own calls.

**Consequences.**
- Horizontal scaling is plain HPA.
- Breaker state is per pod, so a vendor outage is detected a few failures later on each pod. That is acceptable at this scale.
