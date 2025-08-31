# engagement_agent.py

import random
import asyncio
import logging
import json
import redis
from functools import wraps
from typing import Dict, Any

from metrics_collector import MetricsCollector
from database_connection_pooling import DatabaseConnectionPools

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
                    logging.info(f"Cache hit for {cache_key}")
                    return json.loads(cached_data)

                result = await func(instance, *args, **kwargs)
                if result is not None:
                    self.redis_client.setex(cache_key, ttl, json.dumps(result))
                    logging.info(f"Cache set for {cache_key}")
                return result
            return wrapper
        return decorator

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class EngagementAgent:
    def __init__(self, db_pools: DatabaseConnectionPools, metrics_collector: MetricsCollector, redis_config):
        self.db_pools = db_pools
        self.metrics = metrics_collector
        self.cache_manager = CacheManager(redis_config)
        logger.info("EngagementAgent initialized with database pools and metrics collector.")

    async def _fetch_data_from_db(self, pool_name: str, query: str, params: tuple = ()):
        async with self.db_pools.get_pool(pool_name).acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)
                return await cur.fetchall()

    @self.cache_manager.cache_data(ttl=300)
    async def select_ab_variant(self, campaign_id: str) -> str:
        self.metrics.requests_total.labels(agent='EngagementAgent', method='select_ab_variant').inc()
        with self.metrics.request_duration.labels(agent='EngagementAgent', method='select_ab_variant').time():
            try:
                # In a real scenario, this would involve a sophisticated algorithm optimizing for conversion/engagement
                # For now, we'll simulate fetching variants from a 'campaigns' table in PostgreSQL
                query = "SELECT variant_id FROM ab_variants WHERE campaign_id = %s"
                variants_data = await self._fetch_data_from_db('postgresql', query, (campaign_id,))
                variants = [v[0] for v in variants_data]
                if variants:
                    selected_variant = random.choice(variants)
                    logger.info(f"Selected A/B variant {selected_variant} for campaign {campaign_id}")
                    return selected_variant
                logger.warning(f"No A/B variants found for campaign {campaign_id}, returning default.")
                return 'default_variant'
            except Exception as e:
                self.metrics.errors_total.labels(agent='EngagementAgent', method='select_ab_variant').inc()
                logger.error(f"Error selecting A/B variant for campaign {campaign_id}: {e}")
                raise



    @self.cache_manager.cache_data(ttl=300)
    async def personalize_content(self, lead_id: str) -> str:
        self.metrics.requests_total.labels(agent='EngagementAgent', method='personalize_content').inc()
        with self.metrics.request_duration.labels(agent='EngagementAgent', method='personalize_content').time():
            try:
                # In a real scenario, this would involve fetching RFM score from long-term memory (PostgreSQL)
                # For now, we'll simulate fetching RFM score from a 'leads' table
                query = "SELECT rfm_score FROM leads WHERE lead_id = %s"
                result = await self._fetch_data_from_db('postgresql', query, (lead_id,))
                rfm_score = result[0][0] if result else random.uniform(0.1, 0.9) # Placeholder if not found

                if rfm_score > 0.7:
                    content = "highly personalized content"
                elif rfm_score > 0.4:
                    content = "moderately personalized content"
                else:
                    content = "general content"
                logger.info(f"Personalized content for lead {lead_id} with RFM score {rfm_score}: {content}")
                return content
            except Exception as e:
                self.metrics.errors_total.labels(agent='EngagementAgent', method='personalize_content').inc()
                logger.error(f"Error personalizing content for lead {lead_id}: {e}")
                raise

    async def orchestrate_channel(self, lead_id: str, message: str, channel: str) -> str:
        self.metrics.requests_total.labels(agent='EngagementAgent', method='orchestrate_channel').inc()
        with self.metrics.request_duration.labels(agent='EngagementAgent', method='orchestrate_channel').time():
            try:
                # In a real scenario, this would integrate with actual communication APIs (Email, SMS, Social, etc.)
                logger.info(f"Sending '{message}' to lead {lead_id} via {channel}")
                # Simulate async call to external channel API
                await asyncio.sleep(0.1) 
                return f"Message sent to {channel}"
            except Exception as e:
                self.metrics.errors_total.labels(agent='EngagementAgent', method='orchestrate_channel').inc()
                logger.error(f"Error orchestrating channel for lead {lead_id} via {channel}: {e}")
                raise

    async def track_outcome(self, interaction_id: str, outcome_type: str) -> bool:
        self.metrics.requests_total.labels(agent='EngagementAgent', method='track_outcome').inc()
        with self.metrics.request_duration.labels(agent='EngagementAgent', method='track_outcome').time():
            try:
                # In a real scenario, this would update a database (e.g., MongoDB for event tracking)
                # For now, simulate inserting into an 'interactions' collection
                async with self.db_pools.get_pool('mongodb').acquire() as client:
                    db = client.get_database('engagement_db')
                    interactions_collection = db.get_collection('interactions')
                    await interactions_collection.insert_one({
                        'interaction_id': interaction_id,
                        'outcome_type': outcome_type,
                        'timestamp': self.metrics.get_current_timestamp()
                    })
                logger.info(f"Tracking outcome '{outcome_type}' for interaction {interaction_id}")
                return True
            except Exception as e:
                self.metrics.errors_total.labels(agent='EngagementAgent', method='track_outcome').inc()
                logger.error(f"Error tracking outcome '{outcome_type}' for interaction {interaction_id}: {e}")
                raise

    async def engage_lead(self, lead_id: str, campaign_id: str, channel: str) -> Dict[str, Any]:
        self.metrics.requests_total.labels(agent='EngagementAgent', method='engage_lead').inc()
        with self.metrics.request_duration.labels(agent='EngagementAgent', method='engage_lead').time():
            try:
                selected_variant = await self.select_ab_variant(campaign_id)
                personalized_content = await self.personalize_content(lead_id)
                message = f"Campaign {campaign_id} - Variant {selected_variant}: {personalized_content}"
                
                interaction_result = await self.orchestrate_channel(lead_id, message, channel)
                
                interaction_id = f"INT{random.randint(1000000, 9999999)}"
                outcome = random.choice(['conversion', 'click', 'open', 'bounce', 'unsubscribe'])
                await self.track_outcome(interaction_id, outcome)

                logger.info(f"Lead {lead_id} engaged successfully for campaign {campaign_id} via {channel}")
                return {
                    'lead_id': lead_id,
                    'campaign_id': campaign_id,
                    'channel': channel,
                    'selected_variant': selected_variant,
                    'interaction_result': interaction_result,
                    'outcome': outcome
                }
            except Exception as e:
                self.metrics.errors_total.labels(agent='EngagementAgent', method='engage_lead').inc()
                logger.error(f"Error engaging lead {lead_id} for campaign {campaign_id}: {e}")
                raise

async def main():
    # Initialize database connection pools
    db_pools = DatabaseConnectionPools()
    await db_pools.initialize_pools()

    # Initialize metrics collector
    metrics_collector = MetricsCollector()

    redis_conf = {"host": "localhost", "port": 6379, "db": 0}

    ea = EngagementAgent(db_pools, metrics_collector, redis_conf)
    
    # Test with a lead engagement
    lead_to_engage = 'L0000001'
    campaign_to_run = 'CAMP001'
    channel_to_use = 'Email'
    result = await ea.engage_lead(lead_to_engage, campaign_to_run, channel_to_use)
    logger.info(f"Engagement Result: {result}")

    lead_to_engage = 'L0000002'
    campaign_to_run = 'CAMP002'
    channel_to_use = 'SMS'
    result = await ea.engage_lead(lead_to_engage, campaign_to_run, channel_to_use)
    logger.info(f"Engagement Result: {result}")

    async def close(self):
        logger.info("Closing EngagementAgent database pools...")
        await self.db_pools.close_pools()
        logger.info("EngagementAgent database pools closed.")

async def main():
    # Initialize database connection pools
    db_pools = DatabaseConnectionPools()
    await db_pools.initialize_pools()

    # Initialize metrics collector
    metrics_collector = MetricsCollector()

    redis_conf = {"host": "localhost", "port": 6379, "db": 0}

    ea = EngagementAgent(db_pools, metrics_collector, redis_conf)
    
    try:
        # Test with a lead engagement
        lead_to_engage = 'L0000001'
        campaign_to_run = 'CAMP001'
        channel_to_use = 'Email'
        result = await ea.engage_lead(lead_to_engage, campaign_to_run, channel_to_use)
        logger.info(f"Engagement Result: {result}")

        lead_to_engage = 'L0000002'
        campaign_to_run = 'CAMP002'
        channel_to_use = 'SMS'
        result = await ea.engage_lead(lead_to_engage, campaign_to_run, channel_to_use)
        logger.info(f"Engagement Result: {result}")
    finally:
        await ea.close()

if __name__ == "__main__":
    asyncio.run(main())