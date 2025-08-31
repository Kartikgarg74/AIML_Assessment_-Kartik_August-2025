# memory_consolidator.py

import json
import time

# Assuming these are available from previous steps or installed via pip
from redis_short_term_memory import RedisShortTermMemory
from postgresql_long_term_memory import PostgreSQLLongTermMemory
from mongodb_episodic_memory import MongoDBEpisodicMemory
from neo4j_semantic_memory import Neo4jSemanticMemory
import logging
import logging
from log_config import configure_logging

# Configure logging
configure_logging()

class MemoryConsolidator:
    def __init__(self, redis_config, pg_config, mongo_config, neo4j_config, consolidation_config=None):
        self.redis_client = RedisShortTermMemory(**redis_config)
        self.pg_client = PostgreSQLLongTermMemory(**pg_config)
        self.mongo_client = MongoDBEpisodicMemory(**mongo_config)
        self.neo4j_client = Neo4jSemanticMemory(**neo4j_config)

        self.consolidation_config = consolidation_config or {}
        self.batch_size = self.consolidation_config.get('batch_size', 100)
        self.retry_attempts = self.consolidation_config.get('retry_attempts', 3)
        self.retry_delay_seconds = self.consolidation_config.get('retry_delay_seconds', 5)
        self.consolidation_interval_minutes = self.consolidation_config.get('consolidation_interval_minutes', 60)

        # Initialize connections (assuming async methods for real clients)
        # These would typically be awaited in an async startup function
        # For now, we'll assume they are ready or handle connection errors gracefully
        logging.info("MemoryConsolidator initialized. Connections will be established on first use or via explicit async calls.")

    async def _connect_all(self):
        # This method would be called once at application startup
        await self.pg_client.connect()
        await self.pg_client.create_schema_and_table()
        await self.mongo_client.connect()
        # Neo4j driver connects on init, so no explicit connect call here

    async def _close_all(self):
        # This method would be called once at application shutdown
        await self.pg_client.disconnect()
        await self.mongo_client.disconnect()
        await self.neo4j_client.close()

    async def _retry_operation(self, func, *args, **kwargs):
        for attempt in range(self.retry_attempts):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                logging.warning(f"Attempt {attempt + 1}/{self.retry_attempts} failed for {func.__name__}: {e}")
                if attempt < self.retry_attempts - 1:
                    await asyncio.sleep(self.retry_delay_seconds)
                else:
                    logging.error(f"All retry attempts failed for {func.__name__}.")
                    raise

    async def consolidate_conversation(self, lead_id, conversation_context, episode_data):
        logging.info(f"\n[Consolidator] Consolidating memory for lead {lead_id}...")

        try:
            # 1. Extract patterns and update long-term preferences (PostgreSQL)
            rfm_score = conversation_context.get("rfm_score", 500)
            region = conversation_context.get("region", "Unknown")
            preferences = conversation_context.get("preferences", {})

            await self._retry_operation(
                self.pg_client.insert_or_update_memory,
                lead_id, preferences, rfm_score, region
            )

            # 2. Store successful episodes (MongoDB)
            if episode_data.get("outcome") == "converted":
                await self._retry_operation(
                    self.mongo_client.store_episode,
                    episode_data
                )

            # 3. Update knowledge graph (Neo4j) - e.g., product interests
            product_interest = preferences.get("product_interest")
            if product_interest and isinstance(product_interest, list):
                for product in product_interest:
                    await self._retry_operation(self.neo4j_client.create_product_node, product)
                    await self._retry_operation(self.neo4j_client.create_interest_relationship, lead_id, product)

            # 4. Clear short-term memory (Redis) after successful consolidation
            await self._retry_operation(self.redis_client.delete_conversation_context, lead_id)
            logging.info(f"[Consolidator] Finished consolidation for lead {lead_id}.")
        except Exception as e:
            logging.error(f"[Consolidator] Failed to consolidate memory for lead {lead_id}: {e}")
            # Depending on policy, might re-queue for later or log for manual review

    async def periodic_consolidation(self):
        logging.info(f"Starting periodic memory consolidation every {self.consolidation_interval_minutes} minutes...")
        while True:
            try:
                # In a real scenario, this would fetch a batch of contexts from Redis
                # For now, simulate fetching keys that need consolidation
                # This requires RedisShortTermMemory to have a method to list/iterate keys
                # For demonstration, let's assume we get a list of lead_ids from Redis
                # that are marked for consolidation or have expired TTLs.
                logging.info("Fetching lead IDs for consolidation from Redis...")
                # Dummy fetch for demonstration
                lead_ids_to_consolidate = [f"lead_{i}" for i in range(self.batch_size)] # Simulate batch

                if not lead_ids_to_consolidate:
                    logging.info("No lead IDs found for consolidation. Skipping this cycle.")
                else:
                    logging.info(f"Found {len(lead_ids_to_consolidate)} lead IDs for consolidation.")
                    for lead_id in lead_ids_to_consolidate:
                        # Fetch context and episode data from Redis
                        conversation_context = await self.redis_client.get_conversation_context(lead_id)
                        # Assuming episode data is also stored in Redis or derived from context
                        episode_data = {"lead_id": lead_id, "outcome": "converted", "scenario": "periodic_consolidation"} # Dummy episode data

                        if conversation_context:
                            await self.consolidate_conversation(lead_id, conversation_context, episode_data)
                        else:
                            logging.warning(f"No conversation context found for lead {lead_id} in Redis. Skipping.")

            except Exception as e:
                logging.error(f"Error during periodic consolidation: {e}")

            logging.info(f"Periodic consolidation cycle complete. Waiting {self.consolidation_interval_minutes} minutes for next cycle.")
            await asyncio.sleep(self.consolidation_interval_minutes * 60)

    async def run_consolidation_scheduler(self):
        await self.periodic_consolidation()

    async def __aenter__(self):
        await self._connect_all()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._close_all()

async def main():
    # Dummy configurations for demonstration
    redis_conf = {"host": "localhost", "port": 6379, "db": 0}
    pg_conf = {"host": "localhost", "port": 5432, "database": "testdb", "user": "testuser", "password": "testpass"}
    mongo_conf = {"host": "localhost", "port": 27017, "db_name": "episodic_memory_db"}
    neo4j_conf = {"uri": "bolt://localhost:7687", "username": "neo4j", "password": "password"}

    consolidation_conf = {
        "batch_size": 50,
        "retry_attempts": 5,
        "retry_delay_seconds": 2,
        "consolidation_interval_minutes": 1 # For quick testing
    }

    async with MemoryConsolidator(redis_conf, pg_conf, mongo_conf, neo4j_conf, consolidation_conf) as consolidator:
        # Simulate a conversation context from short-term memory
        sample_conversation_context = {
            "last_message": "I am interested in product X and Y.",
            "interaction_count": 3,
            "channel": "web",
            "rfm_score": 920,
            "region": "East",
            "preferences": {"product_interest": ["product_X", "product_Y"], "communication_pref": "email"}
        }

        # Simulate an episode data from the conversation
        sample_episode_data = {
            "lead_id": "lead_001",
            "scenario": "product_inquiry",
            "interaction_type": "web_chat",
            "outcome": "converted",
            "outcome_score": 0.95,
            "timestamp": "2024-01-17T10:30:00Z",
            "details": {"product": "X", "duration": "20min", "conversion_value": 150}
        }

        # To demonstrate Redis interaction, let's manually put something in Redis
        # In a real system, this would be done by the agent
        await consolidator.redis_client.store_conversation_context("lead_001", sample_conversation_context)

        await consolidator.consolidate_conversation("lead_001", sample_conversation_context, sample_episode_data)

        print("\n--- Verifying Long-Term Memory (PostgreSQL) --- (Requires actual DB connection)")
        # pg_memory = await consolidator.pg_client.get_memory("lead_001")
        # print(f"PostgreSQL Memory for lead_001: {pg_memory}")

        print("\n--- Verifying Episodic Memory (MongoDB) --- (Requires actual DB connection)")
        # mongo_episodes = await consolidator.mongo_client.find_episodes({"lead_id": "lead_001"})
        # print(f"MongoDB Episodes for lead_001: {mongo_episodes}")

        print("\n--- Verifying Semantic Memory (Neo4j) --- (Requires actual DB connection)")
        # neo4j_interests = await consolidator.neo4j_client.get_lead_interests("lead_001")
        # print(f"Neo4j Interests for lead_001: {neo4j_interests}")

        print("\n--- Verifying Short-Term Memory (Redis) - should be cleared --- (Requires actual DB connection)")
        # redis_context = await consolidator.redis_client.get_conversation_context("lead_001")
        # print(f"Redis Context for lead_001: {redis_context}")

        # Start the periodic consolidation in a background task
        print("\nStarting periodic consolidation scheduler...")
        consolidation_task = asyncio.create_task(consolidator.run_consolidation_scheduler())

        # Let the scheduler run for a bit
        await asyncio.sleep(consolation_conf["consolidation_interval_minutes"] * 60 * 2 + 5) # Run for 2 cycles + 5 seconds

        consolidation_task.cancel()
        try:
            await consolidation_task
        except asyncio.CancelledError:
            logging.info("Periodic consolidation scheduler cancelled.")

    print("\n--- Memory Consolidator Testing Complete ---")

if __name__ == "__main__":
    # To run this example, you would need local instances of Redis, PostgreSQL, MongoDB, and Neo4j running.
    # You can use Docker Compose to set them up.
    asyncio.run(main())

    def consolidate_conversation(self, lead_id, conversation_context, episode_data):
        print(f"\n[Consolidator] Consolidating memory for lead {lead_id}...")

        # 1. Extract patterns and update long-term preferences (PostgreSQL)
        # This is a simplified example; real pattern extraction would be more complex
        rfm_score = conversation_context.get("rfm_score", 500) # Example RFM score
        region = conversation_context.get("region", "Unknown")
        preferences = conversation_context.get("preferences", {})

        # Update long-term memory
        self.pg_client.insert_or_update_memory(lead_id, preferences, rfm_score, region)

        # 2. Store successful episodes (MongoDB)
        if episode_data.get("outcome") == "converted": # Example condition for "successful"
            self.mongo_client.store_episode(episode_data)

        # 3. Update knowledge graph (Neo4j) - e.g., product interests
        product_interest = preferences.get("product_interest")
        if product_interest and isinstance(product_interest, list):
            for product in product_interest:
                self.neo4j_client.create_product_node(product)
                self.neo4j_client.create_interest_relationship(lead_id, product)

        # 4. Clear short-term memory (Redis) after consolidation
        self.redis_client.delete_conversation_context(lead_id) # This method is in RedisSTM, not DummyRedisSTM
        print(f"[Consolidator] Finished consolidation for lead {lead_id}.")

    def __del__(self):
        # Ensure persistent database connections are closed on object destruction
        if self.pg_client:
            self.pg_client.disconnect()
        if self.mongo_client:
            self.mongo_client.disconnect()
        if self.neo4j_client:
            self.neo4j_client.close()

if __name__ == "__main__":
    # Dummy configurations for demonstration
    redis_conf = {"host": "localhost", "port": 6379, "db": 0}
    pg_conf = {"dbname": "marketing_db", "user": "marketing_user", "password": "password", "host": "localhost", "port": 5432}
    mongo_conf = {"host": "localhost", "port": 27017, "db_name": "episodic_memory_db"}
    neo4j_conf = {"uri": "bolt://localhost:7687", "user": "neo4j", "password": "password"}

    consolidator = MemoryConsolidator(redis_conf, pg_conf, mongo_conf, neo4j_conf)

    # Simulate a conversation context from short-term memory
    sample_conversation_context = {
        "last_message": "I am interested in product X and Y.",
        "interaction_count": 3,
        "channel": "web",
        "rfm_score": 920,
        "region": "East",
        "preferences": {"product_interest": ["product_X", "product_Y"], "communication_pref": "email"}
    }

    # Simulate an episode data from the conversation
    sample_episode_data = {
        "lead_id": "lead_001",
        "scenario": "product_inquiry",
        "interaction_type": "web_chat",
        "outcome": "converted",
        "outcome_score": 0.95,
        "timestamp": "2024-01-17T10:30:00Z",
        "details": {"product": "X", "duration": "20min", "conversion_value": 150}
    }

    # Simulate storing in short-term memory first (this would happen in the agent)
    # For this demo, we'll directly pass the context to consolidator
    # In a real system, the consolidator would fetch from Redis
    
    # To demonstrate Redis interaction, let's manually put something in DummyRedis
    consolidator.redis_client.store_conversation_context("lead_001", sample_conversation_context)

    consolidator.consolidate_conversation("lead_001", sample_conversation_context, sample_episode_data)

    print("\n--- Verifying Long-Term Memory (PostgreSQL) ---")
    pg_memory = consolidator.pg_client.get_memory("lead_001")
    print(f"PostgreSQL Memory for lead_001: {pg_memory}")

    print("\n--- Verifying Episodic Memory (MongoDB) ---")
    mongo_episodes = consolidator.mongo_client.find_episodes({"lead_id": "lead_001"})
    print(f"MongoDB Episodes for lead_001: {mongo_episodes}")

    print("\n--- Verifying Semantic Memory (Neo4j) ---")
    # In a real scenario, you'd query Neo4j directly
    print(f"Neo4j Nodes: {consolidator.neo4j_client.nodes}")
    print(f"Neo4j Relationships: {consolidator.neo4j_client.relationships}")

    print("\n--- Verifying Short-Term Memory (Redis) - should be cleared ---")
    redis_context = consolidator.redis_client.get_conversation_context("lead_001")
    print(f"Redis Context for lead_001: {redis_context}")

    # Simulate another consolidation for an unconverted lead
    sample_conversation_context_2 = {
        "last_message": "Just browsing.",
        "interaction_count": 1,
        "channel": "web",
        "rfm_score": 300,
        "region": "West",
        "preferences": {"product_interest": ["product_Z"], "communication_pref": "none"}
    }
    sample_episode_data_2 = {
        "lead_id": "lead_002",
        "scenario": "browsing",
        "interaction_type": "website_visit",
        "outcome": "abandoned",
        "outcome_score": 0.1,
        "timestamp": "2024-01-17T11:00:00Z",
        "details": {"pages_viewed": 5}
    }
    consolidator.redis_client.store_conversation_context("lead_002", sample_conversation_context_2)
    consolidator.consolidate_conversation("lead_002", sample_conversation_context_2, sample_episode_data_2)

    print("\n--- Verifying Long-Term Memory (PostgreSQL) for lead_002 ---")
    pg_memory_2 = consolidator.pg_client.get_memory("lead_002")
    print(f"PostgreSQL Memory for lead_002: {pg_memory_2}")

    print("\n--- Verifying Episodic Memory (MongoDB) for lead_002 (should not be stored) ---")
    mongo_episodes_2 = consolidator.mongo_client.find_episodes({"lead_id": "lead_002"})
    print(f"MongoDB Episodes for lead_002: {mongo_episodes_2}")

    print("\n--- Verifying Semantic Memory (Neo4j) for lead_002 ---")
    print(f"Neo4j Nodes: {consolidator.neo4j_client.nodes}")
    print(f"Neo4j Relationships: {consolidator.neo4j_client.relationships}")

    print("\n--- Verifying Short-Term Memory (Redis) for lead_002 - should be cleared ---")
    redis_context_2 = consolidator.redis_client.get_conversation_context("lead_002")
    print(f"Redis Context for lead_002: {redis_context_2}")

    # Example of periodic consolidation from Redis to other tiers
    def periodic_consolidation(self, interval_minutes=60):
        """
        Periodically consolidate all conversation contexts from Redis to other memory tiers
        This would run as a background process in production
        """
        while True:
            print(f"\n[Consolidator] Running periodic consolidation at {time.ctime()}")
            
            # In a real system, we'd scan Redis for all conversation keys
            # For this demo, we'll use our dummy stored contexts
            for lead_id in ["lead_001", "lead_002"]:
                context = self.redis_client.get_conversation_context(lead_id)
                if context:
                    # Create minimal episode data for demonstration
                    episode_data = {
                        "lead_id": lead_id,
                        "scenario": "periodic_consolidation",
                        "interaction_type": "auto",
                        "outcome": "processed",
                        "timestamp": time.ctime(),
                        "details": {"source": "redis_consolidation"}
                    }
                    self.consolidate_conversation(lead_id, context, episode_data)
            
            # Sleep until next interval
            time.sleep(interval_minutes * 60)

if __name__ == "__main__":
    # Previous demo code remains unchanged
    pass