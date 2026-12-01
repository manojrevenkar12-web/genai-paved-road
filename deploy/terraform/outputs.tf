output "gateway_role_arn" {
  value = aws_iam_role.gateway.arn
}

output "vendor_key_secret_arn" {
  value = aws_secretsmanager_secret.vendor_key.arn
}

output "oncall_topic_arn" {
  value = aws_sns_topic.oncall.arn
}
