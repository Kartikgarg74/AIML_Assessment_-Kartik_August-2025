import grpc
from mcp import mcp_pb2
from mcp import mcp_pb2_grpc

class MCPClient:
    def __init__(self, host='localhost', port=50051):
        self.channel = grpc.insecure_channel(f'{host}:{port}')
        self.stub = mcp_pb2_grpc.MCPStub(self.channel)

    async def send_handoff_request(self, lead_id: str, source_agent_id: str, target_agent_id: str, reason: str, context_json: str):
        request = mcp_pb2.HandoffRequest(
            lead_id=lead_id,
            source_agent_id=source_agent_id,
            target_agent_id=target_agent_id,
            reason=reason,
            context_json=context_json
        )
        try:
            response = await self.stub.SendHandoffRequest(request)
            print(f"Handoff request sent. Server response: {response.message}")
            return response.success
        except grpc.aio.AioRpcError as e:
            print(f"Error sending handoff request: {e.details}")
            return False

    def send_message(self, message_data):
        message = mcp_pb2.AgentMessage(data=message_data)
        # For a stream-stream RPC, you would typically send a stream of messages
        # For simplicity, this example sends a single message and expects a single response
        # In a real scenario, you'd manage the iterators for streaming
        responses = self.stub.SendMessageToAgent(iter([message]))
        for response in responses:
            return response.data
        return None

    def close(self):
        self.channel.close()

if __name__ == '__main__':
    # Example Usage (assuming a server is running)
    client = MCPClient()
    try:
        response = client.send_message("Hello from client!")
        print(f"Client received: {response}")
        # Example handoff request
        handoff_success = client.send_handoff_request(
            'lead123', 'agent1', 'agent2', 
            'Lead requires specialized attention', 
            '{"data": "some context"}'
        )
        print(f"Handoff request success: {handoff_success}")
    finally:
        client.close()