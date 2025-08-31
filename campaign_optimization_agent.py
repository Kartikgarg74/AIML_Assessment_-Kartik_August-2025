# campaign_optimization_agent.py

import numpy as np
import asyncio
import json
import redis
import functools
import logging
from typing import Dict, Any

from metrics_collector import MetricsCollector
from database_connection_pooling import DatabaseConnectionPools
from rabbitmq_event_bus import RabbitMQEventBus
from predictive_model import PredictiveModel

class CacheManager:
    def __init__(self, redis_config):
        self.redis_client = redis.StrictRedis(
            host=redis_config['host'],
            port=redis_config['port'],
            db=redis_config['db'],
            decode_responses=True
        )
        logger.info("Redis CacheManager initialized.")

    def cache_data(self, ttl: int = 300):
        def decorator(func):
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                # Create a cache key from function arguments
                # Exclude 'self' from args for key generation
                cache_key_parts = [func.__name__] + [str(arg) for arg in args[1:]] + [f"{k}={v}" for k, v in kwargs.items()]
                cache_key = ":".join(cache_key_parts)

                cached_result = self.redis_client.get(cache_key)
                if cached_result:
                    logger.debug(f"Cache hit for {cache_key}")
                    return json.loads(cached_result)

                logger.debug(f"Cache miss for {cache_key}. Executing function...")
                result = await func(*args, **kwargs)
                self.redis_client.setex(cache_key, ttl, json.dumps(result))
                return result
            return wrapper
        return decorator

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class CampaignOptimizationAgent:
    def __init__(self, db_pools: DatabaseConnectionPools, metrics_collector: MetricsCollector, redis_config, event_bus: RabbitMQEventBus):
        self.db_pools = db_pools
        self.metrics = metrics_collector
        self.cache_manager = CacheManager(redis_config)
        self.event_bus = event_bus
        self.predictive_model_ctr = PredictiveModel(model_type='ExponentialSmoothing')
        self.predictive_model_roas = PredictiveModel(model_type='ExponentialSmoothing')
        self.data_file = 'data/campaign_daily.csv' # Assuming this file is in the same directory or accessible path

        # Load and train models on initialization (or a scheduled basis)
        try:
            ctr_series = self.predictive_model_ctr.load_and_prepare_data(self.data_file, 'CTR')
            self.predictive_model_ctr.train_model(ctr_series)
            logger.info("CTR predictive model trained successfully.")

            roas_series = self.predictive_model_roas.load_and_prepare_data(self.data_file, 'ROAS')
            self.predictive_model_roas.train_model(roas_series)
            logger.info("ROAS predictive model trained successfully.")
        except Exception as e:
            logger.error(f"Error training predictive models: {e}")
        logger.info("CampaignOptimizationAgent initialized with database pools, metrics collector, and event bus.")

    async def _fetch_data_from_db(self, pool_name: str, query: str, params: tuple = ()):
        async with self.db_pools.get_pool(pool_name).acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(query, params)
                return await cur.fetchall()

    @self.cache_manager.cache_data(ttl=300)
    async def real_time_analytics(self, campaign_id: str) -> Dict[str, Any]:
        self.metrics.requests_total.labels(agent='CampaignOptimizationAgent', method='real_time_analytics').inc()
        with self.metrics.request_duration.labels(agent='CampaignOptimizationAgent', method='real_time_analytics').time():
            try:
                # Fetch campaign daily data from PostgreSQL
                campaign_daily_query = "SELECT spend, impressions, clicks FROM campaign_daily WHERE campaign_id = %s"
                campaign_data = await self._fetch_data_from_db('postgresql', campaign_daily_query, (campaign_id,))

                total_spend = sum([row[0] for row in campaign_data])
                total_impressions = sum([row[1] for row in campaign_data])
                total_clicks = sum([row[2] for row in campaign_data])
                ctr = (total_clicks / total_impressions) * 100 if total_impressions > 0 else 0
                
                # Fetch conversions from PostgreSQL
                conversions_query = "SELECT value FROM conversions WHERE campaign_id = %s"
                conversions_data = await self._fetch_data_from_db('postgresql', conversions_query, (campaign_id,))
                conversions = sum([row[0] for row in conversions_data])
                roas = (conversions / total_spend) if total_spend > 0 else 0
                
                logger.info(f"Real-time analytics for campaign {campaign_id} calculated.")
                return {
                    'campaign_id': campaign_id,
                    'total_spend': total_spend,
                    'total_impressions': total_impressions,
                    'total_clicks': total_clicks,
                    'ctr': ctr,
                    'roas': roas
                }
            except Exception as e:
                self.metrics.errors_total.labels(agent='CampaignOptimizationAgent', method='real_time_analytics').inc()
                logger.error(f"Error calculating real-time analytics for campaign {campaign_id}: {e}")
                raise

    @self.cache_manager.cache_data(ttl=300)
    async def budget_optimization(self, campaign_id: str, current_budget: float) -> float:
        self.metrics.requests_total.labels(agent='CampaignOptimizationAgent', method='budget_optimization').inc()
        with self.metrics.request_duration.labels(agent='CampaignOptimizationAgent', method='budget_optimization').time():
            try:
                # In a real scenario, this would involve complex algorithms to reallocate budget based on ROAS, CTR, etc.
                analytics = await self.real_time_analytics(campaign_id)
                new_budget = current_budget
                if analytics:
                    if analytics['roas'] > 1.5:
                        new_budget = current_budget * 1.1 # Increase budget by 10%
                        logger.info(f"Increasing budget for {campaign_id} to {new_budget:.2f} due to high ROAS.")
                    elif analytics['roas'] < 1.0:
                        new_budget = current_budget * 0.9 # Decrease budget by 10%
                        logger.info(f"Decreasing budget for {campaign_id} to {new_budget:.2f} due to low ROAS.")
                return new_budget
            except Exception as e:
                self.metrics.errors_total.labels(agent='CampaignOptimizationAgent', method='budget_optimization').inc()
                logger.error(f"Error optimizing budget for campaign {campaign_id}: {e}")
                raise

    async def performance_monitoring(self, campaign_id: str):
        self.metrics.requests_total.labels(agent='CampaignOptimizationAgent', method='performance_monitoring').inc()
        with self.metrics.request_duration.labels(agent='CampaignOptimizationAgent', method='performance_monitoring').time():
            try:
                analytics = await self.real_time_analytics(campaign_id)
                if analytics:
                    if analytics['ctr'] < 2.0:
                        logger.warning(f"ALERT: CTR for campaign {campaign_id} is below 2% ({analytics['ctr']:.2f}%).")
                    if analytics['roas'] < 1.0:
                        logger.warning(f"ALERT: ROAS for campaign {campaign_id} is below 1.0 ({analytics['roas']:.2f}).")
            except Exception as e:
                self.metrics.errors_total.labels(agent='CampaignOptimizationAgent', method='performance_monitoring').inc()
                logger.error(f"Error monitoring performance for campaign {campaign_id}: {e}")
                raise

    async def performance_monitoring(self, campaign_id: str):
        self.metrics.requests_total.labels(agent='CampaignOptimizationAgent', method='performance_monitoring').inc()
        with self.metrics.request_duration.labels(agent='CampaignOptimizationAgent', method='performance_monitoring').time():
            try:
                analytics = await self.real_time_analytics(campaign_id)
                if analytics:
                    if analytics['ctr'] < 2.0:
                        logger.warning(f"ALERT: CTR for campaign {campaign_id} is below 2% ({analytics['ctr']:.2f}%).")
                        await self.event_bus.publish_performance_alert(
                            metric='CTR',
                            value=analytics['ctr'],
                            threshold=2.0,
                            campaign_id=campaign_id
                        )
                    if analytics['roas'] < 1.0:
                        logger.warning(f"ALERT: ROAS for campaign {campaign_id} is below 1.0 ({analytics['roas']:.2f}).")
                        await self.event_bus.publish_performance_alert(
                            metric='ROAS',
                            value=analytics['roas'],
                            threshold=1.0,
                            campaign_id=campaign_id
                        )
            except Exception as e:
                self.metrics.errors_total.labels(agent='CampaignOptimizationAgent', method='performance_monitoring').inc()
                logger.error(f"Error monitoring performance for campaign {campaign_id}: {e}")
                raise

    async def start_event_consumption(self):
        async def handle_performance_alert(event_data):
            metric = event_data.get('metric')
            value = event_data.get('value')
            threshold = event_data.get('threshold')
            campaign_id = event_data.get('campaign_id')
            timestamp = event_data.get('timestamp')

            logger.info(f"Received performance alert: Campaign {campaign_id}, Metric: {metric}, Value: {value}, Threshold: {threshold} at {timestamp}")

            # Integrate predictive alerting
            if metric == "CTR":
                model = self.predictive_model_ctr
            elif metric == "ROAS":
                model = self.predictive_model_roas
            else:
                logger.warning(f"No predictive model for metric: {metric}")
                return

            try:
                # Predict future values (e.g., next 7 days)
                future_prediction = model.predict(7)
                latest_prediction = future_prediction.values()[-1][0] # Get the last predicted value

                logger.info(f"Predicted future {metric} for campaign {campaign_id}: {latest_prediction:.4f}")

                # Trigger alert if predicted value falls below threshold
                if latest_prediction < threshold:
                    logger.warning(f"Predictive alert: {metric} for campaign {campaign_id} is predicted to fall below threshold ({threshold}) with value {latest_prediction:.4f}")
                    # You might want to publish a different type of event for predictive alerts
                    await self.event_bus.publish_performance_alert(
                        metric=f"PREDICTIVE_{metric}",
                        value=latest_prediction,
                        threshold=threshold,
                        campaign_id=campaign_id,
                        alert_type="predictive"
                    )

            except Exception as e:
                logger.error(f"Error during predictive alerting for {metric}: {e}")

        await self.event_bus.consume(
            queue_name='optimizer_queue',
            routing_key='performance_alert_events',
            callback=handle_performance_alert
        )
        logger.info("Started consuming performance_alert_events.")
        
    async def statistical_testing(self, variant_a_data: list, variant_b_data: list) -> str:
        self.metrics.requests_total.labels(agent='CampaignOptimizationAgent', method='statistical_testing').inc()
        with self.metrics.request_duration.labels(agent='CampaignOptimizationAgent', method='statistical_testing').time():
            try:
                # Dummy statistical testing (e.g., A/B test significance)
                # This is a simplified example, a real implementation would use proper statistical tests
                mean_a = np.mean(variant_a_data)
                mean_b = np.mean(variant_b_data)
                
                if mean_a > mean_b * 1.05: # Variant A is 5% better than B
                    result = "Variant A is significantly better"
                elif mean_b > mean_a * 1.05:
                    result = "Variant B is significantly better"
                else:
                    result = "No significant difference"
                logger.info(f"Statistical testing result: {result}")
                return result
            except Exception as e:
                self.metrics.errors_total.labels(agent='CampaignOptimizationAgent', method='statistical_testing').inc()
                logger.error(f"Error during statistical testing: {e}")
                raise

async def main():
    # Initialize database connection pools
    db_pools = DatabaseConnectionPools()
    await db_pools.initialize_pools()

    # Initialize metrics collector
    metrics_collector = MetricsCollector()

    redis_conf = {"host": "localhost", "port": 6379, "db": 0}
    event_bus = RabbitMQEventBus(rabbitmq_host='localhost', rabbitmq_port=5672)
    await event_bus.connect()

    coa = CampaignOptimizationAgent(db_pools, metrics_collector, redis_conf, event_bus)
    
    # Start consuming events in a background task
    asyncio.create_task(coa.start_event_consumption())

    # Test real-time analytics
    analytics_result = await coa.real_time_analytics('CAMP001')
    logger.info(f"Analytics for CAMP001: {analytics_result}")

    # Test budget optimization
    new_budget = await coa.budget_optimization('CAMP001', 1000)
    logger.info(f"New budget for CAMP001: {new_budget}")

    # Test performance monitoring
    await coa.performance_monitoring('CAMP002')

    # Test statistical testing
    variant_a_conversions = [10, 12, 15, 11, 13]
    variant_b_conversions = [8, 9, 10, 7, 9]
    test_result = await coa.statistical_testing(variant_a_conversions, variant_b_conversions)
    logger.info(f"A/B Test Result: {test_result}")

    # Keep the main loop running to allow event consumption
    while True:
        await asyncio.sleep(1) # Keep the event loop alive

    # Close database connection pools and event bus (this part might not be reached in an infinite loop)
    await db_pools.close_pools()
    await event_bus.close()

if __name__ == "__main__":
    asyncio.run(main())