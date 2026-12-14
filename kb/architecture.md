# TommieTix architecture (context for both agents)

TommieTix is a small campus ticket-reservation API for St. Thomas events.
Popular events open for reservations at a set time ("ticket drop"), so traffic
is usually near zero and then spikes for a few minutes.

## Components (all in `infra/`, Terraform)

| Component | Resource name | Notes |
| --- | --- | --- |
| HTTP API (API Gateway v2) | `tommietix-http` | Routes `POST /reservations`, `GET /health` |
| Lambda (Python 3.13) | `tommietix-api` | Code in `app/handler.py`; writes one item per reservation |
| DynamoDB table | `tommietix-reservations` | Partition key `pk`; capacity settings in `infra/main.tf` |
| Log group | `/aws/lambda/tommietix-api` | JSON log lines; EMF metrics |
| Alarm | `tommietix-TicketingDegraded` | `TommieTix/ReservationFailed` Sum >= 5 per minute |
| Dashboard | `tommietix` | Reservations, DynamoDB writes and throttles, Lambda |

## Metrics

- `TommieTix/ReservationSucceeded`, `TommieTix/ReservationFailed` (dimension `Service=reservations`):
  business metrics emitted by the Lambda (EMF).
- `AWS/DynamoDB` `ConsumedWriteCapacityUnits`, `WriteThrottleEvents` (dimension `TableName`).
- `AWS/Lambda` `Invocations`, `Errors`, `Throttles`, `Duration`, `ConcurrentExecutions` (dimension `FunctionName`).

## Failure handling

The Lambda retries a DynamoDB write once, then returns HTTP 503 and logs
`"msg": "reservation failed"` with the DynamoDB `error_code`.

## Decisions

See `docs/adr/`. Accepted risks recorded there are valid hypotheses during an incident.
