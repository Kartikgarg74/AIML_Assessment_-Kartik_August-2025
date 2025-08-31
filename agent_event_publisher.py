import json
import asyncio
from rabbitmq_event_bus import RabbitMQEventBus

class AgentEventPublisher:
    def __init__(self, rabbitmq_bus: RabbitMQEventBus):
        self.bus = rabbitmq_bus

    async def publish_lead_qualified(self, lead_data: dict):
        event = {
            "type": "LeadQualifiedEvent",
            "lead_id": lead_data.get('lead_id'),
            "score": lead_data.get('lead_score'),
            "timestamp": lead_data.get('created_at')
        }
        # The CLAUSE.MD suggests 'lead_qualified_events' as the exchange name
        await asyncio.to_thread(self.bus.publish, 'lead_qualified_events', event)
        print(f"Published LeadQualifiedEvent for lead_id: {lead_data.get('lead_id')}")

    async def publish_interaction_complete(self, interaction_data: dict):
        event = {
            "type": "InteractionCompleteEvent",
            "user_id": interaction_data.get('user_id'),
            "campaign_id": interaction_data.get('campaign_id'),
            "timestamp": interaction_data.get('timestamp')
        }
        await asyncio.to_thread(self.bus.publish, 'interaction_complete_events', event)
        print(f"Published InteractionCompleteEvent for user_id: {interaction_data.get('user_id')}")

    async def publish_performance_alert(self, alert_data: dict):
        event = {
            "type": "PerformanceAlertEvent",
            "metric": alert_data.get('metric'),
            "value": alert_data.get('value'),
            "threshold": alert_data.get('threshold'),
            "timestamp": alert_data.get('timestamp')
        }
        await asyncio.to_thread(self.bus.publish, 'performance_alert_events', event)
        print(f"Published PerformanceAlertEvent for metric: {alert_data.get('metric')}")

    async def publish_handoff_request(self, handoff_data: dict):
        event = {
            "type": "HandoffRequestEvent",
            "lead_id": handoff_data.get('lead_id'),
            "reason": handoff_data.get('reason'),
            "timestamp": handoff_data.get('timestamp')
        }
        await asyncio.to_thread(self.bus.publish, 'handoff_request_events', event)
        print(f"Published HandoffRequestEvent for lead_id: {handoff_data.get('lead_id')}")

# Example Usage
async def main():
    # This connection URL should ideally come from a configuration file
    connection_url = 'amqp://guest:guest@localhost:5672/'
    rabbitmq_bus = RabbitMQEventBus(connection_url)
    publisher = AgentEventPublisher(rabbitmq_bus)

    # Simulate publishing events
    await publisher.publish_lead_qualified({
        'lead_id': 'lead_001',
        'lead_score': 85.5,
        'created_at': '2023-10-27T10:00:00Z'
    })

    await publisher.publish_interaction_complete({
        'user_id': 'user_abc',
        'campaign_id': 'camp_xyz',
        'timestamp': '2023-10-27T10:05:00Z'
    })

    await publisher.publish_performance_alert({
        'metric': 'conversion_rate',
        'value': 0.02,
        'threshold': 0.03,
        'timestamp': '2023-10-27T10:10:00Z'
    })

    await publisher.publish_handoff_request({
        'lead_id': 'lead_002',
        'reason': 'complex_query',
        'timestamp': '2023-10-27T10:15:00Z'
    })

if __name__ == '__main__':
    asyncio.run(main())