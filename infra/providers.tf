terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = ">= 2.4"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project   = "tommietix"
      ManagedBy = "Terraform"
    }
  }
}

variable "aws_region" {
  description = "AWS Region to deploy into (Bedrock must offer Claude here too)"
  type        = string
  default     = "us-east-1"
}
