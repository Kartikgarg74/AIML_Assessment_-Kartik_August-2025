# kafka_producer_consumer.py

from kafka import KafkaProducer, KafkaConsumer
from kafka.errors import KafkaError
import json
import logging
import logging
from log_config import configure_logging

# Configure logging
configure_logging()

class AgentKafkaClient:
    def __init__(self, bootstrap_servers, client_id, agent_type):
        self.bootstrap_servers = bootstrap_servers
        self.client_id = client_id
        self.agent_type = agent_type
        self.producer = None
        self.consumer = None

    async def _init_producer(self):
        if self.producer is None:
            try:
                self.producer = KafkaProducer(
                    bootstrap_servers=self.bootstrap_servers,
                    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                    client_id=self.client_id
                )
                logging.info(f"Producer initialized for client_id: {self.client_id}")
            except KafkaError as e:
                logging.error(f"Error initializing Kafka producer: {e}")
                self.producer = None

    async def _init_consumer(self, topic, group_id, from_beginning=False):
        if self.consumer is None:
            try:
                self.consumer = KafkaConsumer(
                    topic,
                    bootstrap_servers=self.bootstrap_servers,
                    auto_offset_reset='earliest' if from_beginning else 'latest',
                    enable_auto_commit=True,
                    group_id=group_id,
                    value_deserializer=lambda m: json.loads(m.decode('utf-8'))
                )
                logging.info(f"Consumer initialized for topic: {topic}, group_id: {group_id}")
            except KafkaError as e:
                logging.error(f"Error initializing Kafka consumer: {e}")
                self.consumer = None

    async def send_message(self, topic, message):
        await self._init_producer()
        if self.producer:
            try:
                future = self.producer.send(topic, message)
                record_metadata = await asyncio.to_thread(future.get, timeout=10) # Blocking call in a thread
                logging.info(f"Message sent to topic '{record_metadata.topic}' partition {record_metadata.partition} offset {record_metadata.offset}")
                return True
            except KafkaError as e:
                logging.error(f"Failed to send message to topic {topic}: {e}")
                return False
            except Exception as e:
                logging.error(f"Unexpected error sending message: {e}")
                return False
        return False

    async def consume_messages(self, topic, group_id, handler_func, from_beginning=False):
        await self._init_consumer(topic, group_id, from_beginning)
        if self.consumer:
            logging.info(f"Starting to consume messages from topic {topic}...")
            try:
                # KafkaConsumer is not async, so run in a separate thread
                for message in self.consumer:
                    logging.info(f"Received message: Topic={message.topic}, Partition={message.partition}, Offset={message.offset}, Value={message.value}")
                    await handler_func(message.value) # Process message with async handler
            except KafkaError as e:
                logging.error(f"Error consuming messages from topic {topic}: {e}")
            except Exception as e:
                logging.error(f"Unexpected error during message consumption: {e}")
        else:
            logging.warning("Consumer not initialized, cannot consume messages.")

    def close(self):
        if self.producer:
            self.producer.close()
            logging.info("Kafka producer closed.")
        if self.consumer:
            self.consumer.close()
            logging.info("Kafka consumer closed.")

# Dummy message handler for demonstration
async def dummy_message_handler(message):
    print(f"[Dummy Handler] Processing message: {message}")
    await asyncio.sleep(0.5) # Simulate async processing
    print(f"[Dummy Handler] Finished processing message.")

async def main():
    # These would typically come from a configuration file
    BOOTSTRAP_SERVERS = ['localhost:9092'] # Replace with your Kafka broker addresses
    LEAD_QUALIFIED_TOPIC = 'lead-qualified-events'
    INTERACTION_COMPLETE_TOPIC = 'interaction-complete-events'

    # Example Producer Usage
    producer_client = AgentKafkaClient(BOOTSTRAP_SERVERS, 'lead_triage_agent_producer', 'lead_triage')
    message_to_send = {"lead_id": "lead_007", "status": "qualified", "score": 0.95}
    print(f"\n--- Sending message to {LEAD_QUALIFIED_TOPIC} ---")
    success = await producer_client.send_message(LEAD_QUALIFIED_TOPIC, message_to_send)
    print(f"Message sent successfully: {success}")

    # Example Consumer Usage
    consumer_client = AgentKafkaClient(BOOTSTRAP_SERVERS, 'engagement_agent_consumer_group', 'engagement')
    print(f"\n--- Starting consumer for {LEAD_QUALIFIED_TOPIC} ---")
    # Run consumer in a background task to allow producer to send messages
    consumer_task = asyncio.create_task(
        consumer_client.consume_messages(LEAD_QUALIFIED_TOPIC, 'engagement_agent_consumer_group', dummy_message_handler)
    )

    # Give consumer a moment to start and potentially receive messages
    await asyncio.sleep(5) 

    # Send another message while consumer is running
    message_to_send_2 = {"lead_id": "lead_008", "status": "qualified", "score": 0.88}
    print(f"\n--- Sending another message to {LEAD_QUALIFIED_TOPIC} ---")
    success_2 = await producer_client.send_message(LEAD_QUALIFIED_TOPIC, message_to_send_2)
    print(f"Second message sent successfully: {success_2}")

    # Keep main running for a bit to allow consumer to process
    await asyncio.sleep(5)

    # Clean up
    producer_client.close()
    consumer_client.close()
    consumer_task.cancel() # Cancel the consumer task
    try:
        await consumer_task # Await cancellation
    except asyncio.CancelledError:
        print("Consumer task cancelled.")

if __name__ == "__main__":
    # Note: For this example to run, you need a running Kafka instance at localhost:9092
    # You can use Docker to quickly set one up:
    # docker run -p 9092:9092 -e KAFKA_ADVERTISED_LISTENERS=PLAINTEXT://localhost:9092 -e KAFKA_LISTENERS=PLAINTEXT://0.0.0.0:9092 -e KAFKA_ZOOKEEPER_CONNECT=localhost:2181 -t confluentinc/cp-kafka
    # (You might also need Zookeeper: docker run -p 2181:2181 -t confluentinc/cp-zookeeper)
    asyncio.run(main())