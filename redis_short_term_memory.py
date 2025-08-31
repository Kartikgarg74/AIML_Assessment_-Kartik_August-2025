# redis_short_term_memory.py

import redis
import json
import time

class RedisShortTermMemory:
    def __init__(self, host='localhost', port=6379, db=0):
        # In a real scenario, this would connect to a Redis Cluster
        # For simulation, we'll use a single Redis instance.
        self.redis_client = redis.StrictRedis(host=host, port=port, db=db, decode_responses=True)
        print(f"[RedisSTM] Connected to Redis at {host}:{port}")

    def store_conversation_context(self, lead_id, context_data, ttl_days=7):
        key = f"conversation:{lead_id}"
        # Convert context_data to JSON string for storage
        value = json.dumps(context_data)
        # Set TTL in seconds
        ttl_seconds = ttl_days * 24 * 60 * 60
        self.redis_client.setex(key, ttl_seconds, value)
        print(f"[RedisSTM] Stored context for lead {lead_id} with TTL {ttl_days} days.")

    def get_conversation_context(self, lead_id):
        key = f"conversation:{lead_id}"
        value = self.redis_client.get(key)
        if value:
            # Convert JSON string back to dictionary
            context_data = json.loads(value)
            print(f"[RedisSTM] Retrieved context for lead {lead_id}.")
            return context_data
        print(f"[RedisSTM] No context found for lead {lead_id}.")
        return None

    def update_conversation_context(self, lead_id, new_context_data):
        # Retrieve existing context, update it, and store it back
        existing_context = self.get_conversation_context(lead_id)
        if existing_context:
            existing_context.update(new_context_data)
            self.store_conversation_context(lead_id, existing_context)
            print(f"[RedisSTM] Updated context for lead {lead_id}.")
            return True
        print(f"[RedisSTM] Cannot update: No existing context for lead {lead_id}.")
        return False

    def delete_conversation_context(self, lead_id):
        key = f"conversation:{lead_id}"
        deleted_count = self.redis_client.delete(key)
        if deleted_count > 0:
            print(f"[RedisSTM] Deleted context for lead {lead_id}.")
            return True
        print(f"[RedisSTM] No context to delete for lead {lead_id}.")
        return False

if __name__ == "__main__":
    # This part requires a Redis server running on localhost:6379
    # You can run it via Docker: docker run --name some-redis -p 6379:6379 -d redis
    try:
        stm = RedisShortTermMemory()

        lead_id_1 = "lead_001"
        context_1 = {"last_message": "Hello!", "interaction_count": 1, "channel": "email"}

        print("\n--- Storing context ---")
        stm.store_conversation_context(lead_id_1, context_1, ttl_days=0.0001) # Short TTL for testing (approx 8 seconds)

        print("\n--- Retrieving context ---")
        retrieved_context = stm.get_conversation_context(lead_id_1)
        print(f"Retrieved: {retrieved_context}")

        print("\n--- Updating context ---")
        stm.update_conversation_context(lead_id_1, {"interaction_count": 2, "sentiment": "positive"})
        retrieved_context = stm.get_conversation_context(lead_id_1)
        print(f"Updated: {retrieved_context}")

        print("\n--- Waiting for TTL to expire ---")
        time.sleep(10) # Wait longer than the TTL
        expired_context = stm.get_conversation_context(lead_id_1)
        print(f"After TTL: {expired_context}")

        lead_id_2 = "lead_002"
        context_2 = {"last_message": "I need help.", "interaction_count": 5, "channel": "chat"}
        stm.store_conversation_context(lead_id_2, context_2)

        print("\n--- Deleting context ---")
        stm.delete_conversation_context(lead_id_2)
        deleted_context = stm.get_conversation_context(lead_id_2)
        print(f"After deletion: {deleted_context}")

    except redis.exceptions.ConnectionError as e:
        print(f"Error: Could not connect to Redis. Please ensure Redis server is running. {e}")
        print("You can run a Redis server using Docker: docker run --name some-redis -p 6379:6379 -d redis")