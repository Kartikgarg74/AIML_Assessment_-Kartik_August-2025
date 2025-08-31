# jsonrpc_transport.py

import asyncio
import json
import websockets
import aiohttp # For HTTP fallback

class WebSocketClient:
    def __init__(self, uri):
        self.uri = uri
        self.websocket = None

    async def connect(self):
        try:
            self.websocket = await websockets.connect(self.uri)
            print(f"[WebSocketClient] Connected to {self.uri}")
        except Exception as e:
            print(f"[WebSocketClient] Failed to connect to {self.uri}: {e}")
            self.websocket = None

    async def send(self, message):
        if self.websocket and self.websocket.open:
            await self.websocket.send(message)
            return True
        return False

    async def receive(self):
        if self.websocket and self.websocket.open:
            try:
                return await self.websocket.recv()
            except websockets.exceptions.ConnectionClosedOK:
                print("[WebSocketClient] Connection closed normally.")
                return None
            except Exception as e:
                print(f"[WebSocketClient] Error receiving: {e}")
                return None
        return None

    async def close(self):
        if self.websocket:
            await self.websocket.close()
            print(f"[WebSocketClient] Disconnected from {self.uri}")

class HTTPClient:
    def __init__(self, url):
        self.url = url

    async def post(self, payload):
        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(self.url, json=payload) as response:
                    response.raise_for_status() # Raise an exception for bad status codes
                    return await response.json()
            except aiohttp.ClientError as e:
                print(f"[HTTPClient] HTTP request failed to {self.url}: {e}")
                return None

class JSONRPCTransport:
    def __init__(self, websocket_url, http_fallback_url):
        self.websocket_client = WebSocketClient(websocket_url)
        self.http_client = HTTPClient(http_fallback_url)

    async def call_method(self, method, params, transport_preference="websocket"):
        request_id = 1 # In a real system, use a unique ID
        payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": request_id}
        payload_str = json.dumps(payload)

        if transport_preference == "websocket":
            if not self.websocket_client.websocket or not self.websocket_client.websocket.open:
                await self.websocket_client.connect()

            if await self.websocket_client.send(payload_str):
                print(f"[JSONRPCTransport] Sent via WebSocket: {payload_str}")
                response_str = await self.websocket_client.receive()
                if response_str:
                    print(f"[JSONRPCTransport] Received via WebSocket: {response_str}")
                    return json.loads(response_str)
                else:
                    print("[JSONRPCTransport] WebSocket receive failed, falling back to HTTP.")
                    return await self._call_http_fallback(payload)
            else:
                print("[JSONRPCTransport] WebSocket send failed, falling back to HTTP.")
                return await self._call_http_fallback(payload)
        elif transport_preference == "http":
            return await self._call_http_fallback(payload)
        else:
            raise ValueError("Invalid transport preference. Must be 'websocket' or 'http'.")

    async def _call_http_fallback(self, payload):
        print(f"[JSONRPCTransport] Sending via HTTP fallback: {payload}")
        response = await self.http_client.post(payload)
        if response:
            print(f"[JSONRPCTransport] Received via HTTP: {response}")
            return response
        else:
            print("[JSONRPCTransport] HTTP fallback failed.")
            return None

    async def close(self):
        await self.websocket_client.close()

async def main():
    # Dummy URLs for demonstration
    ws_url = "ws://localhost:8765" # Assuming a WebSocket server is running
    http_url = "http://localhost:8000/jsonrpc" # Assuming an HTTP JSON-RPC endpoint

    transport = JSONRPCTransport(ws_url, http_url)

    print("\n--- Testing WebSocket preference (will fail if no WS server) ---")
    # This will likely fail and fall back to HTTP if no WS server is running
    response_ws = await transport.call_method("someMethod", {"param1": "value1"}, "websocket")
    print(f"Final WS attempt response: {response_ws}")

    print("\n--- Testing HTTP preference ---")
    # For this to work, you'd need a simple HTTP server at http://localhost:8000/jsonrpc
    # that accepts POST requests with JSON-RPC payload and returns a JSON response.
    # Example dummy HTTP server response:
    # return web.json_response({"jsonrpc": "2.0", "result": "HTTP response for someMethod", "id": 1})
    response_http = await transport.call_method("anotherMethod", {"param2": "value2"}, "http")
    print(f"Final HTTP attempt response: {response_http}")

    await transport.close()

if __name__ == "__main__":
    # To run this example, you might need to install aiohttp and websockets:
    # pip install aiohttp websockets
    asyncio.run(main())