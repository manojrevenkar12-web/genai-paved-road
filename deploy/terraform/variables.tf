variable "region" {
  type    = string
  default = "eu-west-2"
}

variable "cluster_name" {
  type = string
}

variable "oidc_provider_arn" {
  type        = string
  description = "The EKS cluster's IAM OIDC provider, for IRSA."
}

variable "namespace" {
  type    = string
  default = "genai-platform"
}

variable "image_repository" {
  type    = string
  default = "ghcr.io/manojrevenkar12-web/genai-paved-road"
}

variable "image_tag" {
  type    = string
  default = "0.1.0"
}

variable "vendor_url" {
  type        = string
  default     = ""
  description = "OpenAI-compatible endpoint; empty runs the offline fake vendor."
}

variable "vendor_cidrs" {
  type        = list(string)
  default     = []
  description = "Egress ranges for model vendors, or the egress proxy."
}

variable "frozen_usecases" {
  type    = list(string)
  default = []
}

variable "screen_refusals_per_hour" {
  type    = number
  default = 500
}
