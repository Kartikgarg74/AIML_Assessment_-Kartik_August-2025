# Apache Kafka Event Bus Setup Notes

This document outlines the key considerations and steps for setting up the Apache Kafka event bus as per ADR-001.

## Configuration Details:
- **Technology**: Apache Kafka
- **Partitions**: 12 (4 per agent type: Lead Triage, Engagement, Campaign Optimization)
- **Replication Factor**: 3
- **Message Retention**: 7 days

## Implementation Steps (High-Level):
1.  **Kafka Cluster Deployment**: 
    - Deploy a Kafka cluster (e.g., using Kubernetes with Strimzi, Docker Compose for local development, or a managed service like Confluent Cloud, AWS MSK, Azure Event Hubs).
    - Ensure appropriate sizing for brokers, Zookeeper/Kraft nodes based on anticipated throughput and storage requirements.
2.  **Topic Creation**: 
    - Create necessary Kafka topics for inter-agent communication. Examples:
        - `lead_qualified_events`
        - `interaction_complete_events`
        - `performance_alert_events`
        - `handoff_request_events`
    - Configure topics with 12 partitions and a replication factor of 3.
3.  **Producer/Consumer Setup**: 
    - Implement Kafka producers in each agent service (Lead Triage, Engagement, Campaign Optimization) to send relevant events.
    - Implement Kafka consumers in each agent service to listen for and process events from other agents.
    - Ensure proper error handling, retries, and acknowledgment mechanisms for message delivery.
4.  **Monitoring and Alerting**: 
    - Set up monitoring for Kafka cluster health, topic throughput, consumer lag, etc.
    - Integrate with existing monitoring systems (e.g., Prometheus, Grafana).
5.  **Security**: 
    - Implement authentication (e.g., SASL/SSL) and authorization (e.g., ACLs) for Kafka.
    - Encrypt data in transit and at rest.

## Code Integration (Python Example - Placeholder):

```python
# Example of a Kafka Producer (conceptual)
from kafka import KafkaProducer
import json

producer = KafkaProducer(
    bootstrap_servers=['localhost:9092'], # Replace with your Kafka broker addresses
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

def send_lead_qualified_event(lead_data):
    producer.send('lead_qualified_events', lead_data)
    producer.flush()

# Example of a Kafka Consumer (conceptual)
from kafka import KafkaConsumer

consumer = KafkaConsumer(
    'lead_qualified_events',
    bootstrap_servers=['localhost:9092'], # Replace with your Kafka broker addresses
    auto_offset_reset='earliest',
    enable_auto_commit=True,
    group_id='lead-triage-group',
    value_deserializer=lambda x: json.loads(x.decode('utf-8'))
)

for message in consumer:
    print(f"Received message: {message.value}")
    # Process the lead qualified event
```

**Note**: This file serves as a high-level guide. Actual implementation will require detailed configuration and coding based on the chosen deployment environment and specific requirements.