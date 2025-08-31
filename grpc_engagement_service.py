import functools
import logging
import yaml
import pathlib

import grpc

from concurrent import futures

import agent_services_pb2
import agent_services_pb2_grpc

# RabbitMQ
import pika
import json

from metrics_collector import MetricsCollector
from tls_config import TLSConfig
from mtls_config import MTLSConfig
from tracing_config import configure_tracing
import asyncio

class EngagementServiceImpl(agent_services_pb2_grpc.EngagementServiceServicer):
    def __init__(self, config_path: str = "config/production.yaml"):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = self._load_config()
        self.rabbitmq_channel = self._setup_rabbitmq()

        self.ab_variants_df = self._load_data(self.config['data']['ab_variants_path'])
        self.conversations_df = self._load_data(self.config['data']['conversations_path'])

        self.metrics = MetricsCollector(service_name="engagement_service", prometheus_port=8002)
        self.metrics.start_prometheus_server()

        self.logger.info("EngagementServiceImpl initialized.")

    def _load_config(self, config_path):
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)

    @functools.wraps(agent_services_pb2_grpc.EngagementServiceServicer.SelectVariant)
    @self.metrics.instrument_async_method(endpoint="/EngagementService/SelectVariant", method="POST")
    async def SelectVariant(self, request, context):
        try:
            if not request.user_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('User ID cannot be empty')
                return agent_services_pb2.VariantResponse()

            user_profile = self._get_user_profile(request.user_id)
            if user_profile is None:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'User {request.user_id} not found')
                return agent_services_pb2.VariantResponse()

            # Simple A/B test variant selection based on user_id parity
            variant_id = "A" if request.user_id % 2 == 0 else "B"

            response = agent_services_pb2.VariantResponse(
                variant_id=variant_id
            )
            await self._publish_variant_selected_event(request.user_id, variant_id)
            self.logger.info(f"Selected variant {variant_id} for user {request.user_id}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for user {request.user_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required user data field: {e}')
            return agent_services_pb2.VariantResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for user {request.user_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.VariantResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error selecting variant for user {request.user_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.VariantResponse()

    @functools.wraps(agent_services_pb2_grpc.EngagementServiceServicer.PersonalizeContent)
    @self.metrics.instrument_async_method(endpoint="/EngagementService/PersonalizeContent", method="POST")
    async def PersonalizeContent(self, request, context):
        try:
            if not request.user_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('User ID cannot be empty')
                return agent_services_pb2.ContentResponse()

            user_profile = self._get_user_profile(request.user_id)
            if user_profile is None:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'User {request.user_id} not found')
                return agent_services_pb2.ContentResponse()

            # Simple content personalization based on user's preferred_category
            preferred_category = user_profile.get('preferred_category', 'general')
            relevant_content = self.content_metadata_df[
                self.content_metadata_df['category'] == preferred_category
            ].sample(n=1) if not self.content_metadata_df[self.content_metadata_df['category'] == preferred_category].empty else self.content_metadata_df.sample(n=1)

            personalized_content = relevant_content.iloc[0]['content_text']

            response = agent_services_pb2.ContentResponse(
                personalized_content=personalized_content
            )
            await self._publish_content_personalized_event(request.user_id, personalized_content)
            self.logger.info(f"Personalized content for user {request.user_id}: {preferred_category}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for user {request.user_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required user data field: {e}')
            return agent_services_pb2.ContentResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for user {request.user_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.ContentResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error personalizing content for user {request.user_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.ContentResponse()

    @functools.wraps(agent_services_pb2_grpc.EngagementServiceServicer.OrchestrateCampaign)
    @self.metrics.instrument_async_method(endpoint="/EngagementService/OrchestrateCampaign", method="POST")
    async def OrchestrateCampaign(self, request, context):
        try:
            campaign_config = self.campaign_configs_df[
                self.campaign_configs_df['campaign_id'] == request.campaign_id
            ]

            if not request.campaign_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Campaign ID cannot be empty')
                return agent_services_pb2.CampaignResponse()

            campaign_config = self.campaign_configs_df[
                self.campaign_configs_df['campaign_id'] == request.campaign_id
            ]

            if campaign_config.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Campaign {request.campaign_id} not found')
                return agent_services_pb2.CampaignResponse()

            # Simulate campaign orchestration
            status = "success"
            if campaign_config.iloc[0]['budget'] < 100:
                status = "failed_low_budget"

            response = agent_services_pb2.CampaignResponse(
                status=status
            )
            await self._publish_campaign_orchestrated_event(request.campaign_id, status)
            self.logger.info(f"Orchestrated campaign {request.campaign_id} with status: {status}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for campaign {request.campaign_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required campaign data field: {e}')
            return agent_services_pb2.CampaignResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for campaign {request.campaign_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.CampaignResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error orchestrating campaign {request.campaign_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.CampaignResponse()

    def _get_user_profile(self, user_id):
        profile = self.user_profiles_df[self.user_profiles_df['user_id'] == user_id]
        return profile.iloc[0].to_dict() if not profile.empty else None

    async def _publish_variant_selected_event(self, user_id, variant_id):
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)
        await publisher.publish_variant_selected({
            'user_id': user_id,
            'variant_id': variant_id,
            'timestamp': pd.Timestamp.now().isoformat()
        })

    async def _publish_content_personalized_event(self, user_id, content):
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)
        await publisher.publish_content_personalized({
            'user_id': user_id,
            'content_preview': content[:50] + '...',
            'timestamp': pd.Timestamp.now().isoformat()
        })

    async def _publish_campaign_orchestrated_event(self, campaign_id, status):
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)
        await publisher.publish_campaign_orchestrated({
            'campaign_id': campaign_id,
            'status': status,
            'timestamp': pd.Timestamp.now().isoformat()
        })

async def serve():
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    agent_services_pb2_grpc.add_EngagementServiceServicer_to_server(
        EngagementServiceImpl(), server)

    # Load configuration for TLS and mTLS
    config_path = "config/production.yaml"
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Configure OpenTelemetry tracing
    configure_tracing("engagement-service")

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
    server.add_secure_port('[::]:50053', server_credentials_external)
    logging.info("EngagementService listening securely on port 50053 with TLS")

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
    server.add_secure_port('[::]:50054', server_credentials_internal) # A different port for mTLS
    logging.info("EngagementService listening securely on port 50054 with mTLS")

    await server.start()
    await server.wait_for_termination()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve())