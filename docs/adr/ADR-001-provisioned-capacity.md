# ADR-001: Start the reservations table on fixed provisioned capacity

- **Status:** Accepted (risk accepted, revisit if traffic grows)
- **Date:** 2026-12-14

## Context

TommieTix stores one item per reservation in DynamoDB. Normal traffic is a few
reservations per minute. The cheapest option for steady low traffic is a
provisioned table at 1 write capacity unit (WCU) and 1 read capacity unit.

## Decision

Use `billing_mode = "PROVISIONED"` with 1 RCU / 1 WCU and no auto scaling.

## Consequences

- Lowest fixed cost while the app is idle.
- **Accepted risk:** a burst of reservations (for example a "ticket drop" when a
  popular event opens at noon) can exceed 1 write per second. DynamoDB burst
  capacity absorbs a short spike, after which writes are throttled
  (`ProvisionedThroughputExceededException`) and students see HTTP 503.
- Revisit this decision if `WriteThrottleEvents` or `TommieTix/ReservationFailed`
  ever rise above zero.
