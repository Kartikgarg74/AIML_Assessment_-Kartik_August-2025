import pika
import json
import asyncio

class RabbitMQEventBus:
    def __init__(self, connection_url):
        self.connection = pika.BlockingConnection(pika.URLParameters(connection_url))
        self.channel = self.connection.channel()
        self._setup_exchanges_and_queues()

    def _setup_exchanges_and_queues(self):
        # Exchanges based on your 7,438 agent actions
        exchanges = [
            'lead_qualified_events',
            'interaction_complete_events',
            'performance_alert_events',
            'handoff_request_events'
        ]

        for exchange in exchanges:
            self.channel.exchange_declare(exchange=exchange, exchange_type='topic')

        # Queues for your 3 agent types
        agent_queues = [
            ('lead_triage_queue', 'lead_qualified_events'),
            ('engagement_queue', 'interaction_complete_events'),
            ('optimizer_queue', 'performance_alert_events')
        ]

        for queue_name, exchange in agent_queues:
            self.channel.queue_declare(queue=queue_name, durable=True)
            self.channel.queue_bind(exchange=exchange, queue=queue_name)

    def publish(self, exchange, message):
        self.channel.basic_publish(
            exchange=exchange,
            routing_key='', # Routing key can be empty for fanout or direct exchanges
            body=json.dumps(message)
        )
        print(f" [x] Sent '{message}' to exchange '{exchange}'")

    def consume(self, queue_name, callback):
        self.channel.basic_consume(queue=queue_name, on_message_callback=callback, auto_ack=True)
        print(f' [*] Waiting for messages in {queue_name}. To exit press CTRL+C')
        self.channel.start_consuming()

# Example Usage (for testing purposes)
async def main():
    # This connection URL should ideally come from a configuration file
    connection_url = 'amqp://guest:guest@localhost:5672/'
    bus = RabbitMQEventBus(connection_url)

    # Example of publishing an event
    await asyncio.to_thread(bus.publish, 'lead_qualified_events', {'lead_id': 'lead123', 'status': 'qualified'})

    # Example of consuming messages (this would typically run in a separate process/thread)
    # def callback(ch, method, properties, body):
    #     print(f" [x] Received {body.decode()}")
    # asyncio.to_thread(bus.consume, 'lead_triage_queue', callback)

if __name__ == '__main__':
    # This part is for demonstration and would typically be run in a separate script or service
    # For a real application, you'd have separate publisher and consumer services
    print("RabbitMQEventBus class created. Example usage commented out.")