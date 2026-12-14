"""TommieTix reservations API (AWS Lambda, Python 3.13).

POST /reservations  {"student_id": "...", "event_id": "..."}  -> 201 {"reservation_id": ...}
GET  /health                                                  -> 200 {"ok": true}

Every request emits a CloudWatch Embedded Metric Format (EMF) log line, so the
business metrics TommieTix/ReservationSucceeded and TommieTix/ReservationFailed
appear in CloudWatch without any extra API calls.
"""

import base64
import json
import os
import time
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

TABLE_NAME = os.environ["TABLE_NAME"]

# Fail fast: two attempts, then report the error to the client instead of
# retrying until the Lambda times out.
ddb = boto3.client("dynamodb", config=Config(retries={"max_attempts": 2, "mode": "standard"}))


def _metric(name, **fields):
    print(json.dumps({
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [{
                "Namespace": "TommieTix",
                "Dimensions": [["Service"]],
                "Metrics": [{"Name": name, "Unit": "Count"}],
            }],
        },
        "Service": "reservations",
        name: 1,
        **fields,
    }))


def _response(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def _body(event):
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def handler(event, context):
    route = event.get("routeKey", "")

    if route == "GET /health":
        return _response(200, {"ok": True})

    if route == "POST /reservations":
        body = _body(event)
        student_id = str(body.get("student_id") or "anonymous")[:64]
        event_id = str(body.get("event_id") or "winter-formal")[:64]
        reservation_id = str(uuid.uuid4())
        try:
            ddb.put_item(
                TableName=TABLE_NAME,
                Item={
                    "pk": {"S": f"RES#{reservation_id}"},
                    "event_id": {"S": event_id},
                    "student_id": {"S": student_id},
                    "created_at": {"N": str(int(time.time()))},
                },
            )
        except ClientError as err:
            code = err.response["Error"]["Code"]
            _metric("ReservationFailed", level="ERROR", msg="reservation failed",
                    error_code=code, event_id=event_id)
            return _response(503, {"error": "Ticketing is busy, please try again.", "code": code})

        _metric("ReservationSucceeded", level="INFO", msg="reservation created", event_id=event_id)
        return _response(201, {"reservation_id": reservation_id})

    return _response(404, {"error": "not found"})
