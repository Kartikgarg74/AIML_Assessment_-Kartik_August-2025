# mcp_server.py

import asyncio
import json

class MCPServer:
    def __init__(self, resource_handlers):
        self.handlers = resource_handlers

    async def handle_request(self, request_json):
        try:
            request = json.loads(request_json)
            method = request.get("method")
            params = request.get("params")
            request_id = request.get("id")

            if not method or not isinstance(params, dict):
                return self._create_error_response(request_id, -32600, "Invalid Request")

            # Dispatch to appropriate handler based on method
            if method == "recommendAction":
                if "analytics" in self.handlers:
                    result = await self.handlers["analytics"].recommend_action(params)
                    return self._create_success_response(request_id, result)
                else:
                    return self._create_error_response(request_id, -32000, "Analytics handler not found")
            elif method == "storeMemory":
                if "memory" in self.handlers:
                    result = await self.handlers["memory"].store_memory(params)
                    return self._create_success_response(request_id, result)
                else:
                    return self._create_error_response(request_id, -32000, "Memory handler not found")
            # Add more methods as needed
            else:
                return self._create_error_response(request_id, -32601, "Method not found")

        except json.JSONDecodeError:
            return self._create_error_response(None, -32700, "Parse error")
        except Exception as e:
            return self._create_error_response(request_id, -32000, f"Server error: {str(e)}")

    def _create_success_response(self, request_id, result):
        return json.dumps({"jsonrpc": "2.0", "result": result, "id": request_id})

    def _create_error_response(self, request_id, code, message):
        return json.dumps({"jsonrpc": "2.0", "error": {"code": code, "message": message}, "id": request_id})

# Dummy handlers for demonstration
class DummyAnalyticsHandler:
    async def recommend_action(self, params):
        print(f"[Analytics Handler] Recommending action for: {params}")
        # Simulate some processing
        await asyncio.sleep(0.1)
        return {"action": "send_email", "details": {"template": "promo_A", "lead_id": params.get("lead_id")}} 

class DummyMemoryHandler:
    async def store_memory(self, params):
        print(f"[Memory Handler] Storing memory: {params}")
        # Simulate some processing
        await asyncio.sleep(0.1)
        return {"status": "success", "stored_data": params}

async def main():
    # Initialize handlers
    analytics_handler = DummyAnalyticsHandler()
    memory_handler = DummyMemoryHandler()

    resource_handlers = {
        "analytics": analytics_handler,
        "memory": memory_handler,
    }

    mcp_server = MCPServer(resource_handlers)

    # Simulate incoming requests
    print("\n--- Simulating valid recommendAction request ---")
    request1 = json.dumps({"jsonrpc": "2.0", "method": "recommendAction", "params": {"lead_id": "lead_123", "context": "high_value"}, "id": 1})
    response1 = await mcp_server.handle_request(request1)
    print(f"Response: {response1}")

    print("\n--- Simulating valid storeMemory request ---")
    request2 = json.dumps({"jsonrpc": "2.0", "method": "storeMemory", "params": {"lead_id": "lead_123", "data": {"preferences": {"product_interest": "X"}}}, "id": 2})
    response2 = await mcp_server.handle_request(request2)
    print(f"Response: {response2}")

    print("\n--- Simulating invalid method request ---")
    request3 = json.dumps({"jsonrpc": "2.0", "method": "unknownMethod", "params": {}, "id": 3})
    response3 = await mcp_server.handle_request(request3)
    print(f"Response: {response3}")

    print("\n--- Simulating invalid JSON request ---")
    request4 = json.dumps({"jsonrpc": "2.0", "method": "recommendAction", "params": {"lead_id": "lead_123", "context": "high_value"}, "id": 4})
    response4 = await mcp_server.handle_request(request4)
    print(f"Response: {response4}")

    print("\n--- Simulating request with missing handler ---")
    request5 = json.dumps({"jsonrpc": "2.0", "method": "recommendAction", "params": {"lead_id": "lead_456"}, "id": 5})
    # Temporarily remove analytics handler to simulate missing handler
    temp_handlers = {"memory": memory_handler}
    temp_mcp_server = MCPServer(temp_handlers)
    response5 = await temp_mcp_server.handle_request(request5)
    print(f"Response: {response5}")

    print("\n--- Simulating request with non-existent ID (should be null) ---")
    request6 = json.dumps({"jsonrpc": "2.0", "method": "recommendAction", "params": {"lead_id": "lead_789", "context": "low_value"}})
    response6 = await mcp_server.handle_request(request6)
    print(f"Response: {response6}")

    print("\n--- Simulating request with non-dict params ---")
    request7 = json.dumps({"jsonrpc": "2.0", "method": "recommendAction", "params": "invalid_params", "id": 7})
    response7 = await mcp_server.handle_request(request7)
    print(f"Response: {response7}")

if __name__ == "__main__":
    asyncio.run(main())