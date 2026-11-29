variable "aws_region" {
  description = "AWS region in which to deploy the application."
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name used to tag and name resources."
  type        = string
  default     = "poc"
}

variable "container_image" {
  description = "Application image URI, including tag or digest, pushed to ECR."
  type        = string
}

variable "desired_task_count" {
  description = "Number of Fargate tasks to keep running."
  type        = number
  default     = 1

  validation {
    condition     = var.desired_task_count >= 1 && floor(var.desired_task_count) == var.desired_task_count
    error_message = "desired_task_count must be a positive whole number."
  }
}

variable "container_port" {
  description = "Port on which the application container listens."
  type        = number
  default     = 8000

  validation {
    condition     = var.container_port >= 1 && var.container_port <= 65535
    error_message = "container_port must be between 1 and 65535."
  }
}

variable "openai_secret_arn" {
  description = "ARN of an existing Secrets Manager secret whose value is the OpenAI API key."
  type        = string
  sensitive   = true
}
