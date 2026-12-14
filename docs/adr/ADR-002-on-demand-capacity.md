# ADR-002: Switch the reservations table to on-demand capacity

- **Status:** Accepted
- **Date:** 2026-12-14
- **Supersedes:** ADR-001

## Context

ADR-001 accepted the risk of DynamoDB throttling at 1 WCU for low-traffic
conditions. On 2026-12-14, a ticket-drop burst caused 454
`ProvisionedThroughputExceededException` errors in 30 minutes, with up to 82%
of requests failing at peak. The `tommietix-TicketingDegraded` alarm fired
repeatedly.

The workload is spiky by nature: students rush to reserve tickets when a
popular event opens. Fixed provisioned capacity cannot serve this pattern
without either over-provisioning (wasteful) or throttling (broken).

## Decision

Switch `billing_mode` to `PAY_PER_REQUEST` (on-demand). Remove
`read_capacity` and `write_capacity` from the Terraform resource.

## Consequences

- DynamoDB automatically scales to match demand, eliminating
  `WriteThrottleEvents` during ticket drops.
- Cost shifts from fixed (~$0.57/month for 1 WCU) to per-request
  ($1.25 per million writes). At current volumes (thousands of writes
  per event, a few events per month) the cost remains negligible.
- Aligns with Well-Architected REL07-BP01: use automation when obtaining
  or scaling resources.
- Risk accepted: if write volume ever reaches millions per month,
  revisit whether provisioned capacity with auto-scaling is cheaper.
