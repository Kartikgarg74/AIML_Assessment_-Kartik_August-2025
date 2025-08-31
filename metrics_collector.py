# metrics_collector.py

from prometheus_client import start_http_server, Counter, Gauge, Histogram
import time
import logging
import asyncio

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class MetricsCollector:
    def __init__(self, service_name="ai_agent_platform", prometheus_port=8000):
        self.service_name = service_name
        self.prometheus_port = prometheus_port

        # Define common metrics
        self.requests_total = Counter(
            f'{self.service_name}_requests_total',
            'Total number of requests received.',
            ['endpoint', 'method', 'status']
        )
        self.request_duration_seconds = Histogram(
            f'{self.service_name}_request_duration_seconds',
            'Histogram of request duration in seconds.',
            ['endpoint', 'method'],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 10.0, float('inf'))
        )
        self.in_progress_requests = Gauge(
            f'{self.service_name}_in_progress_requests',
            'Gauge of requests currently being processed.',
            ['endpoint', 'method']
        )
        self.errors_total = Counter(
            f'{self.service_name}_errors_total',
            'Total number of errors encountered.',
            ['endpoint', 'error_type']
        )

        logging.info(f"MetricsCollector initialized for service: {self.service_name}")

    def start_prometheus_server(self):
        try:
            start_http_server(self.prometheus_port)
            logging.info(f"Prometheus metrics server started on port {self.prometheus_port}")
        except Exception as e:
            logging.error(f"Failed to start Prometheus server: {e}")

    def observe_request(self, endpoint, method, status, duration):
        self.requests_total.labels(endpoint=endpoint, method=method, status=status).inc()
        self.request_duration_seconds.labels(endpoint=endpoint, method=method).observe(duration)

    def inc_in_progress(self, endpoint, method):
        self.in_progress_requests.labels(endpoint=endpoint, method=method).inc()

    def dec_in_progress(self, endpoint, method):
        self.in_progress_requests.labels(endpoint=endpoint, method=method).dec()

    def inc_errors(self, endpoint, error_type):
        self.errors_total.labels(endpoint=endpoint, error_type=error_type).inc()

    # Decorator for easily instrumenting functions
    def instrument_async_method(self, endpoint, method):
        def decorator(func):
            @functools.wraps(func)
            async def wrapper(*args, **kwargs):
                self.inc_in_progress(endpoint, method)
                start_time = time.time()
                status = 'success'
                try:
                    result = await func(*args, **kwargs)
                    return result
                except Exception as e:
                    status = 'error'
                    self.inc_errors(endpoint, type(e).__name__)
                    raise
                finally:
                    duration = time.time() - start_time
                    self.dec_in_progress(endpoint, method)
                    self.observe_request(endpoint, method, status, duration)
            return wrapper
        return decorator

    def instrument_sync_method(self, endpoint, method):
        def decorator(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                self.inc_in_progress(endpoint, method)
                start_time = time.time()
                status = 'success'
                try:
                    result = func(*args, **kwargs)
                    return result
                except Exception as e:
                    status = 'error'
                    self.inc_errors(endpoint, type(e).__name__)
                    raise
                finally:
                    duration = time.time() - start_time
                    self.dec_in_progress(endpoint, method)
                    self.observe_request(endpoint, method, status, duration)
            return wrapper
        return decorator

# Example Usage:

# Initialize the metrics collector
metrics = MetricsCollector(prometheus_port=8001) # Use a different port for example

async def simulated_async_task(success=True):
    await asyncio.sleep(0.1) # Simulate work
    if not success:
        raise ValueError("Simulated async error")
    return "Async Result"

def simulated_sync_task(success=True):
    time.sleep(0.05) # Simulate work
    if not success:
        raise TypeError("Simulated sync error")
    return "Sync Result"

class MyService:
    def __init__(self, metrics_collector):
        self.metrics = metrics_collector

    @metrics.instrument_async_method(endpoint="/api/data", method="GET")
    async def get_data(self, should_fail=False):
        logging.info("Executing get_data...")
        return await simulated_async_task(not should_fail)

    @metrics.instrument_sync_method(endpoint="/api/process", method="POST")
    def process_data(self, should_fail=False):
        logging.info("Executing process_data...")
        return simulated_sync_task(not should_fail)

async def main():
    # Start the Prometheus HTTP server in a separate thread/process if running in a long-lived application
    # For this example, we'll just start it and let it run briefly.
    metrics.start_prometheus_server()

    service = MyService(metrics)

    print("\n--- Testing Metrics Collection ---")

    # Simulate async calls
    print("Simulating successful async calls...")
    for _ in range(3):
        try:
            await service.get_data()
        except Exception as e:
            logging.error(f"Caught error: {e}")

    print("Simulating failing async call...")
    try:
        await service.get_data(should_fail=True)
    except Exception as e:
        logging.error(f"Caught error: {e}")

    # Simulate sync calls
    print("Simulating successful sync calls...")
    for _ in range(2):
        try:
            service.process_data()
        except Exception as e:
            logging.error(f"Caught error: {e}")

    print("Simulating failing sync call...")
    try:
        service.process_data(should_fail=True)
    except Exception as e:
        logging.error(f"Caught error: {e}")

    print("\nMetrics are being exposed on http://localhost:8001/metrics")
    print("You can visit this URL in your browser to see the metrics.")
    print("Keeping the server alive for 10 seconds for demonstration...")
    await asyncio.sleep(10)

    print("\n--- Metrics Collection Testing Complete ---")

if __name__ == "__main__":
    asyncio.run(main())