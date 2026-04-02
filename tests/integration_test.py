import grpc
import unittest
import time
import pika
import json
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from grpc_lead_triage_service import LeadTriageServiceImpl
from grpc_engagement_service import EngagementServiceImpl
from grpc_campaign_optimization_service import CampaignOptimizationServiceImpl

# Assuming your proto files are compiled and available
import lead_triage_pb2
import lead_triage_pb2_grpc
import engagement_pb2
import engagement_pb2_grpc
import campaign_optimization_pb2
import campaign_optimization_pb2_grpc

class IntegrationTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Start gRPC servers in separate threads or processes for integration testing
        # For simplicity, we'll assume they are already running or mock them.
        # In a real scenario, you'd use multiprocessing.Process or similar.
        print("Setting up integration tests...")
        # Example: Start Lead Triage Service
        # cls.lead_triage_server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
        # lead_triage_pb2_grpc.add_LeadTriageServiceServicer_to_server(LeadTriageServiceImpl(), cls.lead_triage_server)
        # cls.lead_triage_server.add_insecure_port('[::]:50051')
        # cls.lead_triage_server.start()

        # Establish gRPC channel connections
        # NOTE: insecure_channel is for testing only. Production must use secure_channel with mTLS.
        if os.getenv("ENVIRONMENT") == "production":
            raise RuntimeError("Integration tests must NOT run against production with insecure channels")

        cls.lead_triage_channel = grpc.insecure_channel('localhost:50051')
        cls.lead_triage_stub = lead_triage_pb2_grpc.LeadTriageServiceStub(cls.lead_triage_channel)

        cls.engagement_channel = grpc.insecure_channel('localhost:50052')
        cls.engagement_stub = engagement_pb2_grpc.EngagementServiceStub(cls.engagement_channel)

        cls.campaign_optimization_channel = grpc.insecure_channel('localhost:50053')
        cls.campaign_optimization_stub = campaign_optimization_pb2_grpc.CampaignOptimizationServiceStub(cls.campaign_optimization_channel)

        # RabbitMQ setup
        cls.rabbitmq_connection = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
        cls.rabbitmq_channel = cls.rabbitmq_connection.channel()
        cls.rabbitmq_channel.queue_declare(queue='lead_events')
        cls.rabbitmq_channel.queue_declare(queue='engagement_events')
        cls.rabbitmq_channel.queue_declare(queue='campaign_events')

    @classmethod
    def tearDownClass(cls):
        print("Tearing down integration tests...")
        cls.lead_triage_channel.close()
        cls.engagement_channel.close()
        cls.campaign_optimization_channel.close()
        cls.rabbitmq_connection.close()
        # cls.lead_triage_server.stop(0)

    def test_process_lead_grpc_and_rabbitmq_integration(self):
        print("\nRunning test_process_lead_grpc_and_rabbitmq_integration...")
        lead_data = {"lead_id": "test_lead_123", "source": "web", "value": 100}
        request = lead_triage_pb2.ProcessLeadRequest(lead_data=json.dumps(lead_data))
        
        try:
            response = self.lead_triage_stub.ProcessLead(request)
            self.assertTrue(response.success)
            self.assertEqual(response.message, "Lead processed successfully")

            # Check if message was published to RabbitMQ
            method_frame, properties, body = self.rabbitmq_channel.basic_get(queue='lead_events', auto_ack=True)
            self.assertIsNotNone(method_frame)
            received_event = json.loads(body.decode('utf-8'))
            self.assertEqual(received_event['lead_id'], lead_data['lead_id'])
            self.assertEqual(received_event['event_type'], 'LeadProcessed')
            print(f"Successfully processed lead and received RabbitMQ event: {received_event}")

        except grpc.RpcError as e:
            self.fail(f"gRPC call failed: {e.details}")
        except Exception as e:
            self.fail(f"An unexpected error occurred: {e}")

    def test_select_variant_grpc_integration(self):
        print("\nRunning test_select_variant_grpc_integration...")
        request = engagement_pb2.SelectVariantRequest(user_id="user1", context="homepage")
        try:
            response = self.engagement_stub.SelectVariant(request)
            self.assertIsNotNone(response.variant_id)
            self.assertIn(response.variant_id, ["A", "B", "C"])
            print(f"Successfully selected variant: {response.variant_id}")
        except grpc.RpcError as e:
            self.fail(f"gRPC call failed: {e.details}")

    def test_optimize_budget_grpc_integration(self):
        print("\nRunning test_optimize_budget_grpc_integration...")
        request = campaign_optimization_pb2.OptimizeBudgetRequest(campaign_id="campaign1", current_budget=1000.0)
        try:
            response = self.campaign_optimization_stub.OptimizeBudget(request)
            self.assertGreater(response.optimized_budget, 0)
            print(f"Successfully optimized budget: {response.optimized_budget}")
        except grpc.RpcError as e:
            self.fail(f"gRPC call failed: {e.details}")

if __name__ == '__main__':
    # To run these tests, ensure your gRPC servers are running on the specified ports
    # and RabbitMQ is accessible on localhost.
    # You might need to compile your .proto files first:
    # python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. lead_triage.proto engagement.proto campaign_optimization.proto
    unittest.main()