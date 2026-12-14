# ADR-002: Switch reservations table to on-demand capacity

- **Status:** Accepted
- **Date:** 2026-12-14
- **Supersedes:** ADR-001 (provisioned capacity with accepted throttling risk)

## Context

ADR-001 accepted the risk that 1 WCU provisioned capacity would throttle during
traffic spikes (ticket drops). On 2026-12-14, sustained ticket-drop traffic
caused 310+ `ProvisionedThroughputExceededException` errors in one hour, with a
peak failure rate of 58%. The `tommietix-TicketingDegraded` alarm fired, and
students received HTTP 503 errors.

ADR-001 itself stated: "Revisit this decision if WriteThrottleEvents or
TommieTix/ReservationFailed ever rise above zero." That condition is now met.

## Decision

Switch `aws_dynamodb_table.reservations` from `PROVISIONED` (1 WCU) to
`PAY_PER_REQUEST` (on-demand). On-demand mode automatically scales to match
any request rate without throttling.

## Consequences

- **Reliability:** Eliminates `ProvisionedThroughputExceededException` under
  any traffic pattern, including bursty ticket drops. Aligns with
  Well-Architected REL07-BP01 (use automation when obtaining or scaling
  resources).
- **Cost:** On-demand is ~$1.25/million writes vs. ~$0.65/month for 1 WCU.
  At current volumes (<50k writes/month), cost remains under $1/month.
  If sustained high throughput makes on-demand expensive, revisit with
  provisioned + auto-scaling.
- **Rollback:** Revert `billing_mode` to `PROVISIONED` with explicit
  `read_capacity` / `write_capacity` and `terraform apply`.
