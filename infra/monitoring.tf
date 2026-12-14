# ---------------------------------------------------------------------------
# Operate & monitor: alarm that starts the AIOps agent, plus a dashboard
# ---------------------------------------------------------------------------
resource "aws_cloudwatch_metric_alarm" "ticketing_degraded" {
  alarm_name          = "${local.name}-TicketingDegraded"
  alarm_description   = "Students are failing to reserve tickets (TommieTix/ReservationFailed >= 5 in 1 minute)."
  namespace           = "TommieTix"
  metric_name         = "ReservationFailed"
  dimensions          = { Service = "reservations" }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "${local.name}"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6
        properties = {
          title  = "Reservations per minute"
          region = var.aws_region
          stat   = "Sum"
          period = 60
          view   = "timeSeries"
          metrics = [
            ["TommieTix", "ReservationSucceeded", "Service", "reservations", { color = "#2ca02c" }],
            ["TommieTix", "ReservationFailed", "Service", "reservations", { color = "#d62728" }],
          ]
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6
        properties = {
          title  = "DynamoDB writes: consumed vs throttled"
          region = var.aws_region
          stat   = "Sum"
          period = 60
          view   = "timeSeries"
          metrics = [
            ["AWS/DynamoDB", "ConsumedWriteCapacityUnits", "TableName", aws_dynamodb_table.reservations.name],
            ["AWS/DynamoDB", "WriteThrottleEvents", "TableName", aws_dynamodb_table.reservations.name],
          ]
        }
      },
      {
        type = "metric", x = 0, y = 6, width = 12, height = 6
        properties = {
          title  = "Lambda invocations, errors, throttles"
          region = var.aws_region
          stat   = "Sum"
          period = 60
          view   = "timeSeries"
          metrics = [
            ["AWS/Lambda", "Invocations", "FunctionName", aws_lambda_function.api.function_name],
            ["AWS/Lambda", "Errors", "FunctionName", aws_lambda_function.api.function_name],
            ["AWS/Lambda", "Throttles", "FunctionName", aws_lambda_function.api.function_name],
          ]
        }
      },
      {
        type = "alarm", x = 12, y = 6, width = 12, height = 6
        properties = {
          title  = "Alarm"
          alarms = [aws_cloudwatch_metric_alarm.ticketing_degraded.arn]
        }
      },
    ]
  })
}
