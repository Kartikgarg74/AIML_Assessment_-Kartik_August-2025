import functools
import grpc
from concurrent import futures
import asyncio
import agent_services_pb2
import agent_services_pb2_grpc
import pandas as pd
import logging
import yaml
from pathlib import Path
from tracing_config import configure_tracing

from metrics_collector import MetricsCollector

class CampaignOptimizationServiceImpl(agent_services_pb2_grpc.CampaignOptimizationServiceServicer):
    def __init__(self, config_path: str = "config/production.yaml"):
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)

        # Load datasets
        self.campaign_data_df = pd.read_csv('campaign_data.csv')
        self.ad_spend_data_df = pd.read_csv('ad_spend_data.csv')

        self.metrics = MetricsCollector(service_name="campaign_optimization_service", prometheus_port=8003)
        self.metrics.start_prometheus_server()

        self.logger.info(f"Loaded {len(self.campaign_data_df)} campaign data records")

    def _load_config(self, config_path):
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)

    @functools.wraps(agent_services_pb2_grpc.CampaignOptimizationServiceServicer.OptimizeBudget)
    @self.metrics.instrument_async_method(endpoint="/CampaignOptimizationService/OptimizeBudget", method="POST")
    async def OptimizeBudget(self, request, context):
        try:
            campaign = self.campaign_data_df[
                self.campaign_data_df['campaign_id'] == request.campaign_id
            ]

            if not request.campaign_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Campaign ID cannot be empty')
                return agent_services_pb2.BudgetResponse()

            campaign = self.campaign_data_df[
                self.campaign_data_df['campaign_id'] == request.campaign_id
            ]

            if campaign.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Campaign {request.campaign_id} not found')
                return agent_services_pb2.BudgetResponse()

            # Simple budget optimization: increase budget by 10% if ROI is good
            current_roi = campaign.iloc[0]['roi']
            current_budget = campaign.iloc[0]['budget']
            optimized_budget = current_budget

            if current_roi > self.config['optimization']['roi_threshold']:
                optimized_budget = current_budget * 1.1

            response = agent_services_pb2.BudgetResponse(
                optimized_budget=optimized_budget
            )
            await self._publish_budget_optimized_event(request.campaign_id, optimized_budget)
            self.logger.info(f"Optimized budget for campaign {request.campaign_id}: {optimized_budget}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for campaign {request.campaign_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required campaign data field: {e}')
            return agent_services_pb2.BudgetResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for campaign {request.campaign_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.BudgetResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error optimizing budget for campaign {request.campaign_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.BudgetResponse()

    @functools.wraps(agent_services_pb2_grpc.CampaignOptimizationServiceServicer.AnalyzePerformance)
    @self.metrics.instrument_async_method(endpoint="/CampaignOptimizationService/AnalyzePerformance", method="POST")
    async def AnalyzePerformance(self, request, context):
        try:
            if not request.report_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Report ID cannot be empty')
                return agent_services_pb2.AnalyticsResponse()

            # Assuming report_id maps to campaign_id for simplicity
            campaign_id = request.report_id # Or derive from report_id if needed
            performance_data = self.ad_spend_data_df[
                self.ad_spend_data_df['campaign_id'] == campaign_id
            ]

            if performance_data.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Performance data for {campaign_id} not found')
                return agent_services_pb2.AnalyticsResponse()

            # Aggregate some analytics data
            total_spend = performance_data['spend'].sum()
            total_conversions = performance_data['conversions'].sum()
            cpa = total_spend / total_conversions if total_conversions > 0 else 0

            analytics_summary = f"Total Spend: {total_spend}, Total Conversions: {total_conversions}, CPA: {cpa}"

            response = agent_services_pb2.AnalyticsResponse(
                analytics_data=analytics_summary
            )
            await self._publish_performance_analyzed_event(campaign_id, analytics_summary)
            self.logger.info(f"Analyzed performance for campaign {campaign_id}: {analytics_summary}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for report {request.report_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required report data field: {e}')
            return agent_services_pb2.AnalyticsResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for report {request.report_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.AnalyticsResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error analyzing performance for {request.report_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.AnalyticsResponse()

    @functools.wraps(agent_services_pb2_grpc.CampaignOptimizationServiceServicer.RecommendActions)
    @self.metrics.instrument_async_method(endpoint="/CampaignOptimizationService/RecommendActions", method="POST")
    async def RecommendActions(self, request, context):
        try:
            # Assuming action_id maps to campaign_id for simplicity
            campaign_id = request.action_id
            campaign = self.campaign_data_df[
                self.campaign_data_df['campaign_id'] == campaign_id
            ]

            if not request.action_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Action ID cannot be empty')
                return agent_services_pb2.ActionResponse()

            # Assuming action_id maps to campaign_id for simplicity
            campaign_id = request.action_id
            campaign = self.campaign_data_df[
                self.campaign_data_df['campaign_id'] == campaign_id
            ]

            if campaign.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Campaign {campaign_id} not found for action recommendation')
                return agent_services_pb2.ActionResponse()

            # Simple action recommendation based on ROI
            current_roi = campaign.iloc[0]['roi']
            recommendation = "Maintain current strategy"
            if current_roi < self.config['optimization']['roi_threshold']:
                recommendation = "Consider re-targeting or A/B testing ad creatives"
            elif current_roi > self.config['optimization']['roi_threshold'] * 1.2:
                recommendation = "Scale up successful campaigns"

            response = agent_services_pb2.ActionResponse(
                recommendation=recommendation
            )
            await self._publish_action_recommended_event(campaign_id, recommendation)
            self.logger.info(f"Recommended action for campaign {campaign_id}: {recommendation}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for action {request.action_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required action data field: {e}')
            return agent_services_pb2.ActionResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for action {request.action_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.ActionResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error recommending actions for {request.action_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.ActionResponse()

    async def _publish_budget_optimized_event(self, campaign_id, optimized_budget):
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)
        await publisher.publish_budget_optimized({
            'campaign_id': campaign_id,
            'optimized_budget': optimized_budget,
            'timestamp': pd.Timestamp.now().isoformat()
        })

    async def _publish_performance_analyzed_event(self, campaign_id, analytics_summary):
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)
        await publisher.publish_performance_analyzed({
            'campaign_id': campaign_id,
            'analytics_summary': analytics_summary,
            'timestamp': pd.Timestamp.now().isoformat()
        })

    async def _publish_action_recommended_event(self, campaign_id, recommendation):
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)
        await publisher.publish_action_recommended({
            'campaign_id': campaign_id,
            'recommendation': recommendation,
            'timestamp': pd.Timestamp.now().isoformat()
        })

async def serve():
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    agent_services_pb2_grpc.add_CampaignOptimizationServiceServicer_to_server(
        CampaignOptimizationServiceImpl(), server)

    # Load configuration for TLS and mTLS
    config_path = "config/production.yaml"
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Configure OpenTelemetry tracing
    configure_tracing("campaign-optimization-service")

    # External TLS (for client-server communication)
    tls_config_external = TLSConfig(
        cert_path=config['tls']['server_cert_path'],
        key_path=config['tls']['server_key_path'],
        ca_cert_path=config['tls']['ca_cert_path']
    )
    server_credentials_external = grpc.ssl_server_credentials(
        private_key_and_certificate_chain=[(tls_config_external.key_path, tls_config_external.cert_path)],
        root_certificates=tls_config_external.ca_cert_path
    )
    server.add_secure_port('[::]:50055', server_credentials_external)
    logging.info("CampaignOptimizationService listening securely on port 50055 with TLS")

    # mTLS for inter-service communication
    mtls_config_internal = MTLSConfig(
        ca_cert_path=config['mtls']['ca_cert_path'],
        client_cert_path=config['mtls']['server_cert_path'], # Server acts as client to other services
        client_key_path=config['mtls']['server_key_path']
    )
    server_credentials_internal = grpc.ssl_server_credentials(
        private_key_and_certificate_chain=[(mtls_config_internal.get_grpc_credentials()[1], mtls_config_internal.get_grpc_credentials()[2])],
        root_certificates=mtls_config_internal.get_grpc_credentials()[0],
        require_client_auth=True
    )
    server.add_secure_port('[::]:50056', server_credentials_internal) # A different port for mTLS
    logging.info("CampaignOptimizationService listening securely on port 50056 with mTLS")

    await server.start()
    await server.wait_for_termination()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve())