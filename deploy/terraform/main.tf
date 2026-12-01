# The gateway on an existing EKS cluster: namespace, vendor key in Secrets Manager read through IRSA,
# the Helm release, and CloudWatch alarms that page the platform on-call rota.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.30"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.13"
    }
  }
}

provider "aws" {
  region = var.region
}

data "aws_eks_cluster" "this" {
  name = var.cluster_name
}

data "aws_eks_cluster_auth" "this" {
  name = var.cluster_name
}

provider "kubernetes" {
  host                   = data.aws_eks_cluster.this.endpoint
  cluster_ca_certificate = base64decode(data.aws_eks_cluster.this.certificate_authority[0].data)
  token                  = data.aws_eks_cluster_auth.this.token
}

provider "helm" {
  kubernetes {
    host                   = data.aws_eks_cluster.this.endpoint
    cluster_ca_certificate = base64decode(data.aws_eks_cluster.this.certificate_authority[0].data)
    token                  = data.aws_eks_cluster_auth.this.token
  }
}

locals {
  name = "paved-gateway"
  tags = {
    service = local.name
    owner   = "genai-platform"
    tier    = "critical"
  }
}

resource "kubernetes_namespace" "this" {
  metadata {
    name = var.namespace

    labels = {
      "app.kubernetes.io/part-of" = "genai-platform"
    }
  }
}

resource "aws_secretsmanager_secret" "vendor_key" {
  name        = "${local.name}/vendor-api-key"
  description = "Model vendor API key for the GenAI gateway. Rotated by the platform team."
  tags        = local.tags
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [var.oidc_provider_arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${replace(var.oidc_provider_arn, "/^.*oidc-provider\\//", "")}:sub"
      values   = ["system:serviceaccount:${var.namespace}:${local.name}"]
    }
  }
}

resource "aws_iam_role" "gateway" {
  name               = "${local.name}-irsa"
  assume_role_policy = data.aws_iam_policy_document.assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "read_key" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.vendor_key.arn]
  }
}

resource "aws_iam_role_policy" "read_key" {
  name   = "read-vendor-key"
  role   = aws_iam_role.gateway.id
  policy = data.aws_iam_policy_document.read_key.json
}

resource "helm_release" "gateway" {
  name      = local.name
  namespace = kubernetes_namespace.this.metadata[0].name
  chart     = "${path.module}/../helm/paved-gateway"

  values = [yamlencode({
    image          = { repository = var.image_repository, tag = var.image_tag }
    serviceAccount = { roleArn = aws_iam_role.gateway.arn }
    vendor         = { url = var.vendor_url, secretName = "paved-vendor-key" }
    egress         = { vendorCidrs = var.vendor_cidrs, selfHostedNamespace = "model-serving", dnsNamespace = "kube-system" }
    frozen         = join(",", var.frozen_usecases)
  })]
}

resource "aws_sns_topic" "oncall" {
  name = "${local.name}-oncall"
  tags = local.tags
}

resource "aws_cloudwatch_metric_alarm" "routes_exhausted" {
  alarm_name          = "${local.name}-routes-exhausted"
  alarm_description   = "Every route for a request failed: vendors down beyond failover. Runbook: docs/oncall.md, vendor outage."
  namespace           = "ContainerInsights/Prometheus"
  metric_name         = "paved_vendor_failures_total"
  dimensions          = { Service = local.name }
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 5
  threshold           = 20
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.oncall.arn]
  tags                = local.tags
}

resource "aws_cloudwatch_metric_alarm" "screen_refusals" {
  alarm_name          = "${local.name}-screen-refusals"
  alarm_description   = "Injection screen refusing more than usual: an attack campaign or benign lookalikes. Runbook: docs/oncall.md."
  namespace           = "ContainerInsights/Prometheus"
  metric_name         = "paved_blocked_total"
  dimensions          = { Service = local.name }
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.screen_refusals_per_hour
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.oncall.arn]
  tags                = local.tags
}
