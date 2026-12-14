output "api_url" {
  description = "Base URL of the TommieTix API"
  value       = aws_apigatewayv2_api.http.api_endpoint
}

output "table_name" {
  value = aws_dynamodb_table.reservations.name
}

output "function_name" {
  value = aws_lambda_function.api.function_name
}

output "alarm_name" {
  value = aws_cloudwatch_metric_alarm.ticketing_degraded.alarm_name
}

output "dashboard_url" {
  value = "https://${var.aws_region}.console.aws.amazon.com/cloudwatch/home?region=${var.aws_region}#dashboards/dashboard/${aws_cloudwatch_dashboard.main.dashboard_name}"
}
# Trigger AI coding agent review
