locals {
  name = "support-agent-${var.environment}"

  common_tags = {
    Application = "support-agent"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

resource "aws_ecs_cluster" "app" {
  name = local.name

  tags = local.common_tags
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/${local.name}"
  retention_in_days = 14

  tags = local.common_tags
}
