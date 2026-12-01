# On-call and runbooks

One rota for the gateway, shared by both platform teams. Pages go to the rota; product teams are paged for their own use case's quality, never for platform failures.

## Vendor outage

- **Signal.** `paved_failovers_total` rising; the circuit breaker opens for the vendor.
- **First.** Confirm on the vendor's status page. Failover is automatic; check that fallback models are inside their rate limits.
- **If failover is failing.** Pin affected use cases to their next route in config and redeploy. Do not lower the screen threshold to cut retries.
- **After.** Note the minutes of degraded resolution per use case in the weekly review.

## Spike in screen refusals

- **Signal.** `paved_blocked_total` up by half against the same weekday last week.
- **First.** Sample refused messages (they are redacted) and label them. A real attack campaign is good news; tell security.
- **If they are benign lookalikes.** Add them to `config/redteam.yaml` under `benign`, run the screen tests and `paved dev`, and ship. Never lower the threshold as a quick fix.

## Bad release

- **Signal.** A canary rolled back automatically (no page), or a product team reports lower resolution.
- **First.** If a release on full traffic is worse, roll back to the previous version; the registry keeps it.
- **After.** Add the failing cases to the golden set so the gate catches this next time.

## Suspected data leak

- **Signal.** Output-scan stops spiking, or a report from a customer or security.
- **First.** Freeze the use case at the gateway (add it to `PAVED_FROZEN` and roll the deployment; requests get 423) and page security and data protection.
- **Then.** Pull the request IDs; vaults are per request and are not stored, so check which raw values were in scope.
- **Never.** Copy customer data into the incident channel.
