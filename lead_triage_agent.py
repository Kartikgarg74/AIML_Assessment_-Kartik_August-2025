# lead_triage_agent.py

import asyncio
import logging
import json
import redis
from functools import wraps
from sklearn.ensemble import RandomForestClassifier
from postgresql_long_term_memory import PostgreSQLLongTermMemory # Assuming this is the PostgreSQL client
from metrics_collector import MetricsCollector

class CacheManager:
    def __init__(self, redis_config):
        self.redis_client = redis.Redis(**redis_config)

    def cache_data(self, ttl=3600):
        def decorator(func):
            @wraps(func)
            async def wrapper(instance, *args, **kwargs):
                # Assuming the first argument after self/instance is the key for caching
                if not args:
                    return await func(instance, *args, **kwargs)

                cache_key = f"{func.__name__}:{args[0]}"
                cached_data = self.redis_client.get(cache_key)

                if cached_data:
                    try:
                        logging.info(f"Cache hit for {cache_key}")
                        return json.loads(cached_data)
                    except json.JSONDecodeError:
                        logging.warning(f"Corrupted cache for {cache_key}, treating as miss")
                        self.redis_client.delete(cache_key)

                result = await func(instance, *args, **kwargs)
                if result is not None:
                    self.redis_client.setex(cache_key, ttl, json.dumps(result))
                    logging.info(f"Cache set for {cache_key}")
                return result
            return wrapper
        return decorator

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class LeadTriageAgent:
    def __init__(self, pg_config, metrics_collector: MetricsCollector, redis_config):
        self.pg_client = PostgreSQLLongTermMemory(**pg_config)
        self.model = RandomForestClassifier(random_state=42)
        self.metrics = metrics_collector
        self.cache_manager = CacheManager(redis_config)
        self.leads_data = {}
        self.segments_data = {}
        self.conversations_data = {}

    async def initialize(self):
        logging.info("Initializing LeadTriageAgent...")
        await self.pg_client.connect()
        await self._load_data_from_db()
        await self._train_model()
        logging.info("LeadTriageAgent initialized.")

    async def _load_data_from_db(self):
        logging.info("Loading data from database...")
        self.leads_data = await self.pg_client.fetch_leads()
        self.segments_data = await self.pg_client.fetch_segments()
        self.conversations_data = await self.pg_client.fetch_conversations()
        logging.info("Data loaded.")

    async def _train_model(self):
        logging.info("Training triage model...")
        # For demonstration, let's create dummy features and target from loaded data
        if self.leads_data:
            lead_ids = list(self.leads_data.keys())
            lead_scores = [self.leads_data[lid]['lead_score'] for lid in lead_ids]
            
            # Convert to pandas DataFrame for scikit-learn compatibility
            import pandas as pd
            temp_df = pd.DataFrame({'lead_score': lead_scores}, index=lead_ids)

            X = temp_df[['lead_score']]
            y = pd.cut(temp_df['lead_score'], bins=[0, 30, 70, 100], labels=['Cold Lead', 'General Inquiry', 'Campaign Qualified'])
            self.model.fit(X, y)
            logging.info("Triage model trained.")
        else:
            logging.warning("No lead data available to train the model.")

    @self.metrics.track_requests(agent_name="LeadTriageAgent", method_name="score_lead")
    @self.cache_manager.cache_data(ttl=600)
    async def score_lead(self, lead_id: str):
        logging.info(f"Scoring lead: {lead_id}")
        lead_data = self.leads_data.get(lead_id)
        if lead_data:
            score = lead_data['lead_score']
            prediction = self.model.predict([[score]])[0]
            self.metrics.increment_counter("lead_triage_score_success", tags={"lead_id": lead_id, "category": prediction})
            return prediction
        logging.warning(f"Lead {lead_id} not found for scoring.")
        self.metrics.increment_counter("lead_triage_score_failure", tags={"lead_id": lead_id, "reason": "not_found"})
        return None

    @self.metrics.track_requests(agent_name="LeadTriageAgent", method_name="segment_lead")
    @self.cache_manager.cache_data(ttl=600)
    async def segment_lead(self, lead_id: str):
        logging.info(f"Segmenting lead: {lead_id}")
        # In a real scenario, this would involve complex rule-based matching or ML model
        segment = self.segments_data.get(lead_id, 'Uncategorized')
        self.metrics.increment_counter("lead_triage_segment_success", tags={"lead_id": lead_id, "segment": segment})
        return segment

    @self.metrics.track_requests(agent_name="LeadTriageAgent", method_name="assign_agent")
    async def assign_agent(self, lead_id: str, triage_category: str):
        logging.info(f"Assigning agent for lead {lead_id} with category {triage_category}")
        # Dummy agent assignment logic
        if triage_category == 'Campaign Qualified':
            assigned_agent = 'Agent_A'
        elif triage_category == 'General Inquiry':
            assigned_agent = 'Agent_B'
        else:
            assigned_agent = 'Agent_C'
        self.metrics.increment_counter("lead_triage_agent_assignment", tags={"lead_id": lead_id, "assigned_agent": assigned_agent})
        return assigned_agent

    @self.metrics.track_requests(agent_name="LeadTriageAgent", method_name="process_lead")
    async def process_lead(self, lead_id: str):
        logging.info(f"Processing lead: {lead_id}")
        triage_category = await self.score_lead(lead_id)
        if triage_category:
            segment = await self.segment_lead(lead_id)
            assigned_agent = await self.assign_agent(lead_id, triage_category)
            result = {
                'lead_id': lead_id,
                'triage_category': triage_category,
                'segment': segment,
                'assigned_agent': assigned_agent
            }
            logging.info(f"Successfully processed lead {lead_id}: {result}")
            return result
        logging.error(f"Failed to process lead {lead_id}: Triage category not determined.")
        return None

    async def close(self):
        logging.info("Closing LeadTriageAgent connections...")
        await self.pg_client.disconnect()
        logging.info("LeadTriageAgent connections closed.")

async def main():
    # Dummy configurations for demonstration
    pg_conf = {"host": "localhost", "port": 5432, "database": "testdb", "user": "testuser", "password": "testpass"}
    redis_conf = {"host": "localhost", "port": 6379, "db": 0}
    metrics = MetricsCollector()

    agent = LeadTriageAgent(pg_conf, metrics, redis_conf)
    try:
        await agent.initialize()
        
        # Test with a lead
        lead_to_process = 'L0000005'
        result = await agent.process_lead(lead_to_process)
        if result:
            print(f"Processed Lead: {result}")
        else:
            print(f"Lead {lead_to_process} not found.")

        lead_to_process = 'L0000001'
        result = await agent.process_lead(lead_to_process)
        if result:
            print(f"Processed Lead: {result}")
        else:
            print(f"Lead {lead_to_process} not found.")

        lead_to_process = 'L0000008'
        result = await agent.process_lead(lead_to_process)
        if result:
            print(f"Processed Lead: {result}")
        else:
            print(f"Lead {lead_to_process} not found.")

    finally:
        await agent.close()

if __name__ == "__main__":
    asyncio.run(main())