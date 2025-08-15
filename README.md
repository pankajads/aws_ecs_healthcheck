# ECS Health Check Agent

## Description

This script is a command-line tool to perform a series of health checks on an AWS ECS cluster. It provides a report on cluster settings, container resource utilization, auto-scaling policies, and Application Load Balancer (ALB) health check configurations. This helps in identifying potential issues related to performance, cost, and availability in your ECS environment.

## Prerequisites

- Python 3.x
- `boto3` library
- Configured AWS credentials (e.g., via `~/.aws/credentials` or environment variables) that the specified profile can use.

## Installation

The script requires the `boto3` library. You can install it using pip:

```bash
pip install boto3
```

## Usage

To run the health checker, execute the script from your terminal with the required arguments.

```bash
python healthcheck.py --profile <your-aws-profile> --cluster <your-ecs-cluster-name> [--region <aws-region>]
```

### Arguments

- `--profile`: (Required) The AWS named profile to use for authentication.
- `--cluster`: (Required) The name or ARN of the ECS cluster to check.
- `--region`: (Optional) The AWS region where the cluster is located. Defaults to `us-east-1`.

### Example

```bash
python healthcheck.py --profile my-dev-profile --cluster my-app-cluster --region us-west-2
```

## Checks Performed

The agent performs the following checks:

### 1. ECS Cluster Settings
Displays general information about the cluster, including:
- Cluster ARN, status, and task counts (running, pending).
- Configured cluster settings (e.g., container insights).
- Attached capacity providers.

### 2. Container Sizing
Analyzes the CPU and Memory utilization of each service's containers over the last 30 days to help identify potential over-provisioning or under-provisioning. It reports:
- Defined CPU and Memory limits/reservations for each container.
- Average and Maximum CPU/Memory utilization over the last 30 days.

### 3. Scaling Policies
Reviews the auto-scaling policies and capacity provider strategies for each service to ensure they are configured for high availability and cost-efficiency. It checks:
- The capacity provider strategy (e.g., Fargate, Fargate Spot, EC2 Auto Scaling Groups).
- Configured service auto-scaling policies, including the metric type (e.g., CPUUtilization) and target value.

### 4. ALB/TG Health Checks
Examines the health check settings for Application Load Balancers and their associated Target Groups to ensure they are correctly configured to detect and replace unhealthy tasks. The report includes:
- Health check protocol, port, and path.
- Health check timings (timeout, interval).
- Healthy and unhealthy thresholds.
