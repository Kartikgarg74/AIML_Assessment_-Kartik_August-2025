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

class LeadTriageServiceImpl(agent_services_pb2_grpc.LeadTriageServiceServicer):
    def __init__(self, config_path: str = "config/production.yaml"):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.config = self._load_config()
        self.rabbitmq_channel = self._setup_rabbitmq()

        self.leads_df = self._load_data(self.config['data']['leads_path'])
        self.campaigns_df = self._load_data(self.config['data']['campaigns_path'])

        self.metrics = MetricsCollector(service_name="lead_triage_service", prometheus_port=8001)
        self.metrics.start_prometheus_server()

        self.logger.info("LeadTriageServiceImpl initialized.")

    def _load_config(self, config_path):
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)

    @functools.wraps(agent_services_pb2_grpc.LeadTriageServiceServicer.ProcessLead)
    @self.metrics.instrument_async_method(endpoint="/LeadTriageService/ProcessLead", method="POST")
    async def ProcessLead(self, request, context):
        try:
            # Use your actual leads data from the 5,000 records
            lead_data = self.leads_df[self.leads_df['lead_id'] == request.lead_id]

            if not request.lead_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Lead ID cannot be empty')
                return agent_services_pb2.LeadResponse()

            lead_data = self.leads_df[self.leads_df['lead_id'] == request.lead_id]

            if lead_data.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Lead {request.lead_id} not found in dataset')
                return agent_services_pb2.LeadResponse()

            lead_row = lead_data.iloc[0]

            # Apply your business rules from the data analysis
            segment = self._determine_segment(lead_row)

            response = agent_services_pb2.LeadResponse(
                lead_id=request.lead_id,
                triage_category=lead_row['triage_category'],  # From your data
                segment=segment,
                assigned_agent=lead_row['assigned_engagement_agent']  # From your data
            )

            # Publish event to RabbitMQ
            await self._publish_lead_processed_event(lead_row, segment)

            self.logger.info(f"Processed lead {request.lead_id}: {segment}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for lead {request.lead_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required lead data field: {e}')
            return agent_services_pb2.LeadResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for lead {request.lead_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.LeadResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error processing lead {request.lead_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.LeadResponse()

    @functools.wraps(agent_services_pb2_grpc.LeadTriageServiceServicer.ScoreLead)
    @self.metrics.instrument_async_method(endpoint="/LeadTriageService/ScoreLead", method="POST")
    async def ScoreLead(self, request, context):
        try:
            lead_data = self.leads_df[self.leads_df['lead_id'] == request.lead_id]

            if not request.lead_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Lead ID cannot be empty')
                return agent_services_pb2.ScoreResponse()

            lead_data = self.leads_df[self.leads_df['lead_id'] == request.lead_id]

            if lead_data.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Lead {request.lead_id} not found in dataset')
                return agent_services_pb2.ScoreResponse()

            lead_row = lead_data.iloc[0]
            score = float(lead_row['lead_score'])

            response = agent_services_pb2.ScoreResponse(
                lead_id=request.lead_id,
                score=score
            )
            self.logger.info(f"Scored lead {request.lead_id}: {score}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for lead {request.lead_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required lead data field: {e}')
            return agent_services_pb2.ScoreResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for lead {request.lead_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.ScoreResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error scoring lead {request.lead_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.ScoreResponse()

    @functools.wraps(agent_services_pb2_grpc.LeadTriageServiceServicer.SegmentLead)
    @self.metrics.instrument_async_method(endpoint="/LeadTriageService/SegmentLead", method="POST")
    async def SegmentLead(self, request, context):
        try:
            lead_data = self.leads_df[self.leads_df['lead_id'] == request.lead_id]

            if not request.lead_id:
                context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
                context.set_details('Lead ID cannot be empty')
                return agent_services_pb2.SegmentResponse()

            lead_data = self.leads_df[self.leads_df['lead_id'] == request.lead_id]

            if lead_data.empty:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f'Lead {request.lead_id} not found in dataset')
                return agent_services_pb2.SegmentResponse()

            lead_row = lead_data.iloc[0]
            segment = self._determine_segment(lead_row)

            response = agent_services_pb2.SegmentResponse(
                lead_id=request.lead_id,
                segment=segment
            )
            self.logger.info(f"Segmented lead {request.lead_id}: {segment}")
            return response

        except KeyError as e:
            self.logger.error(f"Missing expected data field for lead {request.lead_id}: {e}")
            context.set_code(grpc.StatusCode.FAILED_PRECONDITION)
            context.set_details(f'Missing required lead data field: {e}')
            return agent_services_pb2.SegmentResponse()
        except ValueError as e:
            self.logger.error(f"Data conversion error for lead {request.lead_id}: {e}")
            context.set_code(grpc.StatusCode.INVALID_ARGUMENT)
            context.set_details(f'Invalid data format: {e}')
            return agent_services_pb2.SegmentResponse()
        except Exception as e:
            self.logger.error(f"Unexpected error segmenting lead {request.lead_id}: {e}", exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f'An unexpected error occurred: {str(e)}')
            return agent_services_pb2.SegmentResponse()

    def _determine_segment(self, lead_data):
        """Apply your business logic based on the data analysis"""
        if lead_data['lead_score'] >= 70:
            return "High-Intent"
        elif lead_data['lead_score'] >= 40:
            return "Medium-Intent"
        return "Low-Intent"

    async def _publish_lead_processed_event(self, lead_data, segment):
        """Publish to your RabbitMQ event bus"""
        from agent_event_publisher import AgentEventPublisher
        from rabbitmq_event_bus import RabbitMQEventBus

        bus = RabbitMQEventBus(self.config['rabbitmq']['connection_url'])
        publisher = AgentEventPublisher(bus)

        await publisher.publish_lead_qualified({
            'lead_id': lead_data['lead_id'],
            'lead_score': float(lead_data['lead_score']),
            'segment': segment,
            'created_at': str(lead_data['created_at'])
        })

async def serve():
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    agent_services_pb2_grpc.add_LeadTriageServiceServicer_to_server(
        LeadTriageServiceImpl(), server)

    # Load configuration for TLS and mTLS
    config_path = "config/production.yaml"
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Configure OpenTelemetry tracing
    configure_tracing("lead-triage-service")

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
    server.add_secure_port('[::]:50051', server_credentials_external)
    logging.info("LeadTriageService listening securely on port 50051 with TLS")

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
    server.add_secure_port('[::]:50052', server_credentials_internal) # A different port for mTLS
    logging.info("LeadTriageService listening securely on port 50052 with mTLS")

    await server.start()
    await server.wait_for_termination()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve())