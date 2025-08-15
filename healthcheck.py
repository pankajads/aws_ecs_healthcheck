"""
This module will contain the logic for the ECS Health Check Agent.
"""

import argparse
import boto3
from datetime import datetime, timedelta

class ECSHealthChecker:
    """
    A class to perform health checks on an AWS ECS environment.
    """

    def __init__(self, profile, region, cluster):
        """
        Initializes the health checker with AWS credentials and target cluster.
        """
        self.session = boto3.Session(profile_name=profile, region_name=region)
        self.ecs_client = self.session.client('ecs')
        self.elbv2_client = self.session.client('elbv2')
        self.cloudwatch_client = self.session.client('cloudwatch')
        self.autoscaling_client = self.session.client('application-autoscaling')
        self.cluster = cluster

    def run_checks(self):
        """
        Runs all the health checks.
        """
        print(f"Starting health check for cluster: {self.cluster}")
        
        self.review_cluster_settings()
        self.review_container_sizing()
        self.review_scaling_policies()
        self.review_alb_health_checks()

        print("Health check completed.")

    def review_cluster_settings(self):
        """
        Reviews the ECS cluster settings.
        """
        print("\n--- 1. Reviewing ECS Cluster Settings ---")
        try:
            response = self.ecs_client.describe_clusters(clusters=[self.cluster])
            if not response['clusters']:
                print(f"Error: Cluster '{self.cluster}' not found.")
                return

            cluster_info = response['clusters'][0]
            
            print(f"Cluster ARN: {cluster_info['clusterArn']}")
            print(f"Status: {cluster_info['status']}")
            print(f"Running Tasks: {cluster_info['runningTasksCount']}")
            print(f"Pending Tasks: {cluster_info['pendingTasksCount']}")
            print(f"Active Services: {cluster_info['activeServicesCount']}")

            print("\nSettings:")
            for setting in cluster_info['settings']:
                print(f"  - {setting['name']}: {setting['value']}")

            print("\nCapacity Providers:")
            if cluster_info['capacityProviders']:
                for cp in cluster_info['capacityProviders']:
                    print(f"  - {cp}")
            else:
                print("  - None")

        except Exception as e:
            print(f"An error occurred: {e}")

    def review_container_sizing(self):
        """
        Analyzes container sizing based on one month of data.
        """
        print("\n--- 2. Reviewing Container Sizing ---")
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=30)

        try:
            services = self.ecs_client.list_services(cluster=self.cluster)['serviceArns']
            for service_arn in services:
                service_info = self.ecs_client.describe_services(cluster=self.cluster, services=[service_arn])['services'][0]
                service_name = service_info['serviceName']
                task_definition_arn = service_info['taskDefinition']
                
                task_def = self.ecs_client.describe_task_definition(taskDefinition=task_definition_arn)['taskDefinition']

                print(f"\nAnalyzing Service: {service_name}")
                
                for container_def in task_def['containerDefinitions']:
                    container_name = container_def['name']
                    cpu = container_def.get('cpu', 'N/A')
                    memory = container_def.get('memory', 'N/A')
                    memory_reservation = container_def.get('memoryReservation', 'N/A')

                    print(f"  Container: {container_name}")
                    print(f"    Defined CPU: {cpu}")
                    print(f"    Defined Memory: {memory}")
                    print(f"    Defined Memory Reservation: {memory_reservation}")

                    # Get CloudWatch metrics
                    cpu_metrics = self.cloudwatch_client.get_metric_statistics(
                        Namespace='AWS/ECS',
                        MetricName='CPUUtilization',
                        Dimensions=[{'Name': 'ClusterName', 'Value': self.cluster}, {'Name': 'ServiceName', 'Value': service_name}],
                        StartTime=start_time,
                        EndTime=end_time,
                        Period=86400, # Daily
                        Statistics=['Average', 'Maximum']
                    )

                    mem_metrics = self.cloudwatch_client.get_metric_statistics(
                        Namespace='AWS/ECS',
                        MetricName='MemoryUtilization',
                        Dimensions=[{'Name': 'ClusterName', 'Value': self.cluster}, {'Name': 'ServiceName', 'Value': service_name}],
                        StartTime=start_time,
                        EndTime=end_time,
                        Period=86400, # Daily
                        Statistics=['Average', 'Maximum']
                    )

                    if cpu_metrics['Datapoints']:
                        avg_cpu = sum(d['Average'] for d in cpu_metrics['Datapoints']) / len(cpu_metrics['Datapoints'])
                        max_cpu = max(d['Maximum'] for d in cpu_metrics['Datapoints'])
                        print(f"    Avg CPU Utilization (30d): {avg_cpu:.2f}%")
                        print(f"    Max CPU Utilization (30d): {max_cpu:.2f}%")
                    else:
                        print("    No CPU utilization data found.")

                    if mem_metrics['Datapoints']:
                        avg_mem = sum(d['Average'] for d in mem_metrics['Datapoints']) / len(mem_metrics['Datapoints'])
                        max_mem = max(d['Maximum'] for d in mem_metrics['Datapoints'])
                        print(f"    Avg Memory Utilization (30d): {avg_mem:.2f}%")
                        print(f"    Max Memory Utilization (30d): {max_mem:.2f}%")
                    else:
                        print("    No Memory utilization data found.")

        except Exception as e:
            print(f"An error occurred: {e}")

    def review_scaling_policies(self):
        """
        Evaluates scaling policies and capacity providers.
        """
        print("\n--- 3. Reviewing Scaling Policies ---")
        try:
            services = self.ecs_client.list_services(cluster=self.cluster)['serviceArns']
            for service_arn in services:
                service_info = self.ecs_client.describe_services(cluster=self.cluster, services=[service_arn])['services'][0]
                service_name = service_info['serviceName']
                
                print(f"\nAnalyzing Service: {service_name}")

                # Capacity Provider Strategy
                if 'capacityProviderStrategy' in service_info and service_info['capacityProviderStrategy']:
                    print("  Capacity Provider Strategy:")
                    for item in service_info['capacityProviderStrategy']:
                        print(f"    - Provider: {item['capacityProvider']}, Base: {item.get('base', 'N/A')}, Weight: {item['weight']}")
                else:
                    print("  No Capacity Provider Strategy defined.")

                # Auto Scaling Policies
                response = self.autoscaling_client.describe_scaling_policies(
                    ServiceNamespace='ecs',
                    ResourceId=f"service/{self.cluster}/{service_name}"
                )
                
                if response['ScalingPolicies']:
                    print("  Auto Scaling Policies:")
                    for policy in response['ScalingPolicies']:
                        print(f"    - Policy Name: {policy['PolicyName']}")
                        print(f"      Type: {policy['PolicyType']}")
                        if 'TargetTrackingScalingPolicyConfiguration' in policy:
                            config = policy['TargetTrackingScalingPolicyConfiguration']
                            print(f"      Metric: {config['PredefinedMetricSpecification']['PredefinedMetricType']}")
                            print(f"      Target Value: {config['TargetValue']}")
                else:
                    print("  No Auto Scaling Policies found.")

        except Exception as e:
            print(f"An error occurred while reviewing scaling policies: {e}")

    def review_alb_health_checks(self):
        """
        Assess ALB and Target Group health check settings.
        """
        print("\n--- 4. Reviewing ALB/TG Health Checks ---")
        try:
            services = self.ecs_client.list_services(cluster=self.cluster)['serviceArns']
            for service_arn in services:
                service_info = self.ecs_client.describe_services(cluster=self.cluster, services=[service_arn])['services'][0]
                service_name = service_info['serviceName']

                if 'loadBalancers' in service_info and service_info['loadBalancers']:
                    print(f"\nAnalyzing Service: {service_name}")
                    for lb in service_info['loadBalancers']:
                        if 'targetGroupArn' in lb:
                            tg_arn = lb['targetGroupArn']
                            print(f"  Target Group: {tg_arn}")
                            
                            tg_response = self.elbv2_client.describe_target_groups(TargetGroupArns=[tg_arn])
                            if tg_response['TargetGroups']:
                                tg = tg_response['TargetGroups'][0]
                                print(f"    Protocol: {tg['Protocol']}")
                                print(f"    Port: {tg['Port']}")
                                print(f"    HealthCheck Protocol: {tg.get('HealthCheckProtocol')}")
                                print(f"    HealthCheck Port: {tg.get('HealthCheckPort')}")
                                print(f"    HealthCheck Path: {tg.get('HealthCheckPath')}")
                                print(f"    HealthCheck Timeout: {tg.get('HealthCheckTimeoutSeconds')}s")
                                print(f"    HealthCheck Interval: {tg.get('HealthCheckIntervalSeconds')}s")
                                print(f"    Healthy Threshold: {tg.get('HealthyThresholdCount')}")
                                print(f"    Unhealthy Threshold: {tg.get('UnhealthyThresholdCount')}")
                else:
                    print(f"\nService {service_name} is not associated with a load balancer.")

        except Exception as e:
            print(f"An error occurred while reviewing ALB/TG health checks: {e}")

def main():
    """
    Main function to run the health checker.
    """
    parser = argparse.ArgumentParser(description="ECS Health Check Agent")
    parser.add_argument("--profile", required=True, help="AWS profile to use.")
    parser.add_argument("--region", default="us-east-1", help="AWS region.")
    parser.add_argument("--cluster", required=True, help="ECS Cluster ARN or name.")
    
    args = parser.parse_args()

    checker = ECSHealthChecker(args.profile, args.region, args.cluster)
    checker.run_checks()

if __name__ == "__main__":
    main()
