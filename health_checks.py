# health_checks.py

import asyncio
import logging
from kafka import KafkaAdminClient
from kafka.errors import NoBrokersAvailable, KafkaError
import redis
import psycopg2
from pymongo import MongoClient
from neo4j import GraphDatabase

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class HealthChecker:
    def __init__(self, config):
        self.config = config

    async def check_kafka_connectivity(self):
        kafka_config = self.config.get('kafka', {})
        bootstrap_servers = kafka_config.get('bootstrap_servers', '').split(',')
        if not bootstrap_servers:
            logging.warning("Kafka bootstrap servers not configured.")
            return False, "Kafka: Not configured"

        try:
            # KafkaAdminClient is used for administrative operations like checking broker connectivity
            admin_client = KafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=10000)
            # Listing topics is a good way to check connectivity and authorization
            topics = await asyncio.to_thread(admin_client.list_topics)
            admin_client.close()
            logging.info(f"Kafka connectivity check successful. Topics found: {len(topics)}")
            return True, "Kafka: OK"
        except NoBrokersAvailable:
            logging.error("Kafka: No brokers available.")
            return False, "Kafka: No brokers available"
        except KafkaError as e:
            logging.error(f"Kafka connectivity check failed: {e}")
            return False, f"Kafka: Error - {e}"
        except Exception as e:
            logging.error(f"Unexpected error during Kafka health check: {e}")
            return False, f"Kafka: Unexpected Error - {e}"

    async def check_redis_connectivity(self):
        redis_config = self.config.get('redis', {})
        host = redis_config.get('host')
        port = redis_config.get('port')
        password = redis_config.get('password')

        if not host or not port:
            logging.warning("Redis host or port not configured.")
            return False, "Redis: Not configured"

        try:
            r = redis.StrictRedis(host=host, port=port, password=password, socket_connect_timeout=5)
            await asyncio.to_thread(r.ping) # Check connection
            logging.info("Redis connectivity check successful.")
            return True, "Redis: OK"
        except redis.exceptions.ConnectionError as e:
            logging.error(f"Redis connectivity check failed: {e}")
            return False, f"Redis: Connection Error - {e}"
        except Exception as e:
            logging.error(f"Unexpected error during Redis health check: {e}")
            return False, f"Redis: Unexpected Error - {e}"

    async def check_postgresql_connectivity(self):
        pg_config = self.config.get('postgresql', {})
        host = pg_config.get('host')
        port = pg_config.get('port')
        database = pg_config.get('database')
        user = pg_config.get('user')
        password = pg_config.get('password')

        if not all([host, port, database, user, password]):
            logging.warning("PostgreSQL connection details not fully configured.")
            return False, "PostgreSQL: Not configured"

        try:
            conn = await asyncio.to_thread(psycopg2.connect, host=host, port=port, database=database, user=user, password=password, connect_timeout=5)
            conn.close()
            logging.info("PostgreSQL connectivity check successful.")
            return True, "PostgreSQL: OK"
        except psycopg2.OperationalError as e:
            logging.error(f"PostgreSQL connectivity check failed: {e}")
            return False, f"PostgreSQL: Connection Error - {e}"
        except Exception as e:
            logging.error(f"Unexpected error during PostgreSQL health check: {e}")
            return False, f"PostgreSQL: Unexpected Error - {e}"

    async def check_mongodb_connectivity(self):
        mongo_config = self.config.get('mongodb', {})
        host = mongo_config.get('host')
        port = mongo_config.get('port')
        username = mongo_config.get('username')
        password = mongo_config.get('password')
        auth_source = mongo_config.get('auth_source', 'admin')

        if not all([host, port]):
            logging.warning("MongoDB host or port not configured.")
            return False, "MongoDB: Not configured"

        try:
            client = MongoClient(host=host, port=port, username=username, password=password, authSource=auth_source, serverSelectionTimeoutMS=5000)
            await asyncio.to_thread(client.admin.command, 'ping') # The ping command is cheap and does not require auth
            client.close()
            logging.info("MongoDB connectivity check successful.")
            return True, "MongoDB: OK"
        except Exception as e:
            logging.error(f"MongoDB connectivity check failed: {e}")
            return False, f"MongoDB: Connection Error - {e}"

    async def check_neo4j_connectivity(self):
        neo4j_config = self.config.get('neo4j', {})
        uri = neo4j_config.get('uri')
        username = neo4j_config.get('username')
        password = neo4j_config.get('password')

        if not uri:
            logging.warning("Neo4j URI not configured.")
            return False, "Neo4j: Not configured"

        try:
            driver = GraphDatabase.driver(uri, auth=(username, password), connection_timeout=5)
            await asyncio.to_thread(driver.verify_connectivity) # Verify connection
            driver.close()
            logging.info("Neo4j connectivity check successful.")
            return True, "Neo4j: OK"
        except Exception as e:
            logging.error(f"Neo4j connectivity check failed: {e}")
            return False, f"Neo4j: Connection Error - {e}"

    async def run_all_checks(self):
        results = {}
        checks = [
            ("kafka", self.check_kafka_connectivity),
            ("redis", self.check_redis_connectivity),
            ("postgresql", self.check_postgresql_connectivity),
            ("mongodb", self.check_mongodb_connectivity),
            ("neo4j", self.check_neo4j_connectivity),
        ]

        for name, check_func in checks:
            status, message = await check_func()
            results[name] = {"status": "UP" if status else "DOWN", "message": message}
        return results

async def main():
    # Dummy configuration for demonstration. In a real app, load from production.yaml
    dummy_config = {
        "kafka": {"bootstrap_servers": "localhost:9092"},
        "redis": {"host": "localhost", "port": 6379},
        "postgresql": {"host": "localhost", "port": 5432, "database": "testdb", "user": "testuser", "password": "testpass"},
        "mongodb": {"host": "localhost", "port": 27017},
        "neo4j": {"uri": "bolt://localhost:7687", "username": "neo4j", "password": "password"}
    }

    health_checker = HealthChecker(dummy_config)
    print("\nRunning all health checks...")
    results = await health_checker.run_all_checks()
    for service, result in results.items():
        print(f"Service: {service}, Status: {result['status']}, Message: {result['message']}")

if __name__ == "__main__":
    # This main function is for demonstration purposes.
    # To run it, you would need local instances of Kafka, Redis, PostgreSQL, MongoDB, and Neo4j running.
    # For example, using Docker Compose.
    asyncio.run(main())