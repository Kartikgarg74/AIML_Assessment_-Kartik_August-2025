import grpc
from concurrent import futures
import time

from mcp import mcp_pb2
from mcp import mcp_pb2_grpc

_ONE_DAY_IN_SECONDS = 60 * 60 * 24

class MCPServicer(mcp_pb2_grpc.MCPServicer):
    def SendMessageToAgent(self, request_iterator, context):
        for request in request_iterator:
            print(f"Server received: {request.data}")
            # For simplicity, echo back the received message
            yield mcp_pb2.AgentMessage(data=f"Echo: {request.data}")

    def SendHandoffRequest(self, request, context):
        print(f"Server received Handoff Request for lead {request.lead_id} from {request.source_agent_id} to {request.target_agent_id}. Reason: {request.reason}. Context: {request.context_json}")
        # In a real scenario, this would trigger actual handoff logic
        return mcp_pb2.AgentMessage(data=f"Handoff request for lead {request.lead_id} processed.")

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    mcp_pb2_grpc.add_MCPServicer_to_server(MCPServicer(), server)
    server.add_insecure_port('[::]:50051')
    server.start()
    print("MCP Server started on port 50051")
    try:
        while True:
            time.sleep(_ONE_DAY_IN_SECONDS)
    except KeyboardInterrupt:
        server.stop(0)

if __name__ == '__main__':
    serve()