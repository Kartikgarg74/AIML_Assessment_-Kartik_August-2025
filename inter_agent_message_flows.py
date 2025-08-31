# inter_agent_message_flows.py

import collections
import json
import asyncio
import logging
from mcp.mcp_client import MCPClient

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MessageBus:
    def __init__(self):
        self.queues = collections.defaultdict(asyncio.Queue)
        self.mcp_client = MCPClient('localhost', 50051) # Assuming MCP server runs on localhost:50051

    async def publish(self, topic, message):
        try:
            serialized_message = json.dumps(message)
            await self.queues[topic].put(serialized_message)
            logger.info(f"[MessageBus] Published to '{topic}': {serialized_message}")
        except TypeError as e:
            logger.error(f"[MessageBus] Failed to serialize message for topic '{topic}': {e}")

    async def subscribe(self, topic, consumer_name):
        logger.info(f"[MessageBus] {consumer_name} subscribing to '{topic}'")
        while True:
            try:
                serialized_message = await self.queues[topic].get()
                message = json.loads(serialized_message)
                logger.info(f"[MessageBus] {consumer_name} received from '{topic}': {message}")
                yield message
                # Simulate acknowledgment
                self.queues[topic].task_done()
            except json.JSONDecodeError as e:
                logger.error(f"[MessageBus] Failed to deserialize message for topic '{topic}': {e}")
            except Exception as e:
                logger.error(f"[MessageBus] An error occurred during subscription for topic '{topic}': {e}")
            await asyncio.sleep(0.01) # Yield control to event loop

# --- Agent Simulators (simplified for message flow demonstration) ---

class LeadTriageAgentSimulator:
    def __init__(self, message_bus):
        self.message_bus = message_bus

    async def qualify_lead(self, lead_id, score):
        logger.info(f"[LTA] Qualifying lead {lead_id} with score {score}")
        event = {"type": "LeadQualifiedEvent", "lead_id": lead_id, "score": score}
        await self.message_bus.publish("lead_qualified_events", event)

class EngagementAgentSimulator:
    def __init__(self, message_bus):
        self.message_bus = message_bus

    async def start_listening(self):
        async for event in self.message_bus.subscribe("lead_qualified_events", "EngagementAgent"): 
            try:
                logger.info(f"[EA] Processing LeadQualifiedEvent for lead {event['lead_id']}")
                # Simulate interaction and then publish InteractionCompleteEvent
                interaction_status = "completed"
                interaction_event = {"type": "InteractionCompleteEvent", "lead_id": event['lead_id'], "status": interaction_status}
                await self.message_bus.publish("interaction_complete_events", interaction_event)
            except Exception as e:
                logger.error(f"[EA] Error processing LeadQualifiedEvent for lead {event.get('lead_id', 'N/A')}: {e}")

    async def request_handoff(self, lead_id: str, source_agent_id: str, target_agent_id: str, reason: str, context: Optional[Dict[str, Any]] = None):
        logger.info(f"[EA] Requesting handoff for lead {lead_id} from {source_agent_id} to {target_agent_id} for reason: {reason}")
        context_json = json.dumps(context) if context is not None else "{}"
        success = await self.message_bus.mcp_client.send_handoff_request(lead_id, source_agent_id, target_agent_id, reason, context_json)
        if success:
            logger.info(f"[EA] Handoff request successfully sent via MCP for lead {lead_id}")
        else:
            logger.error(f"[EA] Failed to send handoff request via MCP for lead {lead_id}")

class CampaignOptimizationAgentSimulator:
    def __init__(self, message_bus):
        self.message_bus = message_bus

    async def start_listening(self):
        async for event in self.message_bus.subscribe("interaction_complete_events", "CampaignOptimizationAgent"): 
            try:
                logger.info(f"[COA] Processing InteractionCompleteEvent for lead {event['lead_id']}")
                # Simulate campaign optimization based on interaction
                if event['status'] == "completed":
                    logger.info(f"[COA] Optimizing campaign based on successful interaction for lead {event['lead_id']}")
            except Exception as e:
                logger.error(f"[COA] Error processing InteractionCompleteEvent for lead {event.get('lead_id', 'N/A')}: {e}")

    async def send_performance_alert(self, campaign_id, metric, value):
        logger.info(f"[COA] Sending performance alert for campaign {campaign_id}")
        event = {"type": "PerformanceAlertEvent", "campaign_id": campaign_id, "metric": metric, "value": value}
        await self.message_bus.publish("performance_alert_events", event)

# --- Main execution to demonstrate message flows ---
async def main():
    message_bus = MessageBus()

    lta = LeadTriageAgentSimulator(message_bus)
    ea = EngagementAgentSimulator(message_bus)
    coa = CampaignOptimizationAgentSimulator(message_bus)

    # Create tasks for agents to listen
    ea_task = asyncio.create_task(ea.start_listening())
    coa_task = asyncio.create_task(coa.start_listening())

    logger.info("\n--- Simulating Message Flows ---")

    # LTA qualifies a lead, sending event to EA
    await lta.qualify_lead("lead_123", 0.85)
    await asyncio.sleep(0.1) # Give EA time to process and publish

    # EA requests a handoff
    await ea.request_handoff(
        lead_id="lead_123",
        source_agent_id="engagement_agent",
        target_agent_id="human_agent",
        reason="Lead requires human intervention",
        context={"additional_info": "some data"}
    )
    await asyncio.sleep(0.1)

    # COA sends a performance alert
    await coa.send_performance_alert("campaign_XYZ", "CTR", 1.5)
    await asyncio.sleep(0.1)

    logger.info("\n--- Message Flow Simulation Complete ---")

    # Cancel tasks to allow graceful exit
    ea_task.cancel()
    coa_task.cancel()
    try:
        await ea_task
        await coa_task
    except asyncio.CancelledError:
        logger.info("Agent listening tasks cancelled.")

if __name__ == "__main__":
    asyncio.run(main())