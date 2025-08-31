# database_connection_pooling.py

import asyncio
import asyncpg
import redis.asyncio as redis
from neo4j.asyncio import AsyncGraphDatabase
from motor.motor_asyncio import AsyncIOMotorClient
import logging
import yaml
from log_config import configure_logging

# Configure logging
configure_logging()

class DatabaseConnectionPools:
    def __init__(self, config):
        self.config = config
        self.pg_pool = None
        self.redis_pool = None
        self.mongo_client = None
        self.neo4j_driver = None

    async def init_postgresql_pool(self):
        pg_config = self.config.get('postgresql', {})
        if not all([pg_config.get('host'), pg_config.get('database'), pg_config.get('user'), pg_config.get('password')]):
            logging.warning("PostgreSQL configuration incomplete. Skipping pool initialization.")
            return

        try:
            self.pg_pool = await asyncpg.create_pool(
                host=pg_config['host'],
                port=pg_config.get('port', 5432),
                database=pg_config['database'],
                user=pg_config['user'],
                password=pg_config['password'],
                min_size=pg_config.get('min_connections', 5),
                max_size=pg_config.get('max_connections', 20),
                timeout=pg_config.get('pool_timeout', 300) # seconds
            )
            logging.info("PostgreSQL connection pool initialized.")
        except Exception as e:
            logging.error(f"Error initializing PostgreSQL pool: {e}")

    async def init_redis_pool(self):
        redis_config = self.config.get('redis', {})
        if not all([redis_config.get('host'), redis_config.get('port')]):
            logging.warning("Redis configuration incomplete. Skipping pool initialization.")
            return

        try:
            self.redis_pool = await aioredis.create_redis_pool(
                f"redis://{redis_config['host']}:{redis_config['port']}",
                password=redis_config.get('password'),
                db=redis_config.get('db', 0),
                minsize=redis_config.get('min_connections', 5),
                maxsize=redis_config.get('max_connections', 10)
            )
            logging.info("Redis connection pool initialized.")
        except Exception as e:
            logging.error(f"Error initializing Redis pool: {e}")

    async def init_mongodb_client(self):
        mongo_config = self.config.get('mongodb', {})
        if not all([mongo_config.get('host'), mongo_config.get('port')]):
            logging.warning("MongoDB configuration incomplete. Skipping client initialization.")
            return

        try:
            uri = f"mongodb://{mongo_config['host']}:{mongo_config['port']}"
            if mongo_config.get('username') and mongo_config.get('password'):
                uri = f"mongodb://{mongo_config['username']}:{mongo_config['password']}@{mongo_config['host']}:{mongo_config['port']}/?authSource={mongo_config.get('auth_source', 'admin')}"
            self.mongo_client = AsyncIOMotorClient(uri)
            # The actual connection is made on first operation, but we can ping to verify
            await self.mongo_client.admin.command('ping')
            logging.info("MongoDB client initialized.")
        except Exception as e:
            logging.error(f"Error initializing MongoDB client: {e}")

    async def init_neo4j_driver(self):
        neo4j_config = self.config.get('neo4j', {})
        if not neo4j_config.get('uri'):
            logging.warning("Neo4j URI incomplete. Skipping driver initialization.")
            return

        try:
            self.neo4j_driver = AsyncGraphDatabase.driver(
                neo4j_config['uri'],
                auth=(neo4j_config.get('username'), neo4j_config.get('password'))
            )
            # Verify connectivity
            await self.neo4j_driver.verify_connectivity()
            logging.info("Neo4j driver initialized.")
        except Exception as e:
            logging.error(f"Error initializing Neo4j driver: {e}")

    async def initialize_all_pools(self):
        await self.init_postgresql_pool()
        await self.init_redis_pool()
        await self.init_mongodb_client()
        await self.init_neo4j_driver()

    async def close_all_pools(self):
        if self.pg_pool:
            await self.pg_pool.close()
            logging.info("PostgreSQL pool closed.")
        if self.redis_pool:
            self.redis_pool.close()
            await self.redis_pool.wait_closed()
            logging.info("Redis pool closed.")
        if self.mongo_client:
            self.mongo_client.close()
            logging.info("MongoDB client closed.")
        if self.neo4j_driver:
            await self.neo4j_driver.close()
            logging.info("Neo4j driver closed.")

# Example Usage (assuming a config dictionary is available)
async def main():
    # Dummy configuration for demonstration
    dummy_config = {
        "postgresql": {
            "host": "localhost", "port": 5432, "database": "testdb",
            "user": "testuser", "password": "testpass",
            "min_connections": 1, "max_connections": 2
        },
        "redis": {
            "host": "localhost", "port": 6379
        },
        "mongodb": {
            "host": "localhost", "port": 27017
        },
        "neo4j": {
            "uri": "bolt://localhost:7687", "username": "neo4j", "password": "password"
        }
    }

    pools = DatabaseConnectionPools(dummy_config)
    print("\n--- Initializing Database Connection Pools ---")
    await pools.initialize_all_pools()

    # You can now use pools.pg_pool, pools.redis_pool, etc. in your application
    # For example, to get a connection from the PostgreSQL pool:
    if pools.pg_pool:
        try:
            async with pools.pg_pool.acquire() as connection:
                result = await connection.fetchval("SELECT 1;")
                print(f"PostgreSQL connection test: {result}")
        except Exception as e:
            print(f"PostgreSQL connection test failed: {e}")

    if pools.redis_pool:
        try:
            await pools.redis_pool.set('test_key', 'test_value')
            value = await pools.redis_pool.get('test_key')
            print(f"Redis connection test: {value.decode()}")
        except Exception as e:
            print(f"Redis connection test failed: {e}")

    if pools.mongo_client:
        try:
            db = pools.mongo_client.testdb
            await db.testcollection.insert_one({"message": "Hello from MongoDB"})
            doc = await db.testcollection.find_one({"message": "Hello from MongoDB"})
            print(f"MongoDB connection test: {doc}")
        except Exception as e:
            print(f"MongoDB connection test failed: {e}")

    if pools.neo4j_driver:
        try:
            async with pools.neo4j_driver.session() as session:
                result = await session.run("RETURN 1 as num")
                record = await result.single()
                print(f"Neo4j connection test: {record['num']}")
        except Exception as e:
            print(f"Neo4j connection test failed: {e}")

    print("\n--- Closing Database Connection Pools ---")
    await pools.close_all_pools()
    print("\n--- Database Connection Pooling Testing Complete ---")

if __name__ == "__main__":
    # Note: To run this example, you would need local instances of PostgreSQL, Redis, MongoDB, and Neo4j running.
    # You can use Docker Compose to set them up.
    asyncio.run(main())