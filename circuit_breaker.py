# circuit_breaker.py

import time
import functools
import logging
import asyncio

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class CircuitBreaker:
    def __init__(self, failure_threshold, recovery_timeout, detection_interval):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.detection_interval = detection_interval
        self.failures = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
        self.lock = asyncio.Lock()

    async def _record_failure(self):
        async with self.lock:
            self.failures += 1
            self.last_failure_time = time.time()
            logging.warning(f"Circuit Breaker: Recorded failure. Total failures: {self.failures}")
            if self.failures >= self.failure_threshold and self.state == 'CLOSED':
                self.state = 'OPEN'
                logging.error(f"Circuit Breaker: State changed to OPEN due to {self.failures} failures.")

    async def _record_success(self):
        async with self.lock:
            if self.state == 'HALF_OPEN' or self.state == 'OPEN':
                self.state = 'CLOSED'
                self.failures = 0
                self.last_failure_time = None
                logging.info("Circuit Breaker: State changed to CLOSED. Failures reset.")
            elif self.state == 'CLOSED':
                self.failures = 0 # Reset failures on success in CLOSED state too

    async def _check_state(self):
        async with self.lock:
            if self.state == 'OPEN':
                if self.last_failure_time and (time.time() - self.last_failure_time > self.recovery_timeout):
                    self.state = 'HALF_OPEN'
                    logging.info("Circuit Breaker: State changed to HALF_OPEN (recovery timeout reached).")
                else:
                    return False # Still OPEN
            elif self.state == 'HALF_OPEN':
                # In HALF_OPEN, allow one request to pass to test service health
                pass
            return True # CLOSED or HALF_OPEN

    def __call__(self, func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            can_proceed = await self._check_state()
            if not can_proceed and self.state == 'OPEN':
                logging.warning(f"Circuit Breaker: Function '{func.__name__}' blocked. Circuit is OPEN.")
                raise CircuitBreakerOpenException(f"Circuit for {func.__name__} is OPEN")

            try:
                result = await func(*args, **kwargs)
                await self._record_success()
                return result
            except Exception as e:
                await self._record_failure()
                if self.state == 'HALF_OPEN':
                    # If a failure occurs in HALF_OPEN, immediately go back to OPEN
                    async with self.lock:
                        self.state = 'OPEN'
                        logging.error(f"Circuit Breaker: State changed back to OPEN after failure in HALF_OPEN.")
                raise # Re-raise the original exception
        return wrapper

class CircuitBreakerOpenException(Exception):
    """Exception raised when the circuit breaker is open."""
    pass

# Example Usage:

async def unreliable_service_call(succeed=True):
    if succeed:
        logging.info("Service call successful.")
        return "Data"
    else:
        logging.error("Service call failed.")
        raise ValueError("Simulated service error")

async def main():
    # Configure circuit breaker: 3 failures to open, 10 seconds recovery, 5 seconds detection (not directly used in this simple decorator)
    cb = CircuitBreaker(failure_threshold=3, recovery_timeout=10, detection_interval=5)

    # Decorate the unreliable service call
    protected_service_call = cb(unreliable_service_call)

    print("\n--- Testing Circuit Breaker ---")

    # Simulate some successful calls
    for i in range(2):
        try:
            print(f"Attempt {i+1}: Calling service (expect success)")
            result = await protected_service_call(succeed=True)
            print(f"Result: {result}")
            await asyncio.sleep(0.1)
        except CircuitBreakerOpenException as e:
            print(f"Caught exception: {e}")
        except Exception as e:
            print(f"Caught unexpected exception: {e}")

    # Simulate failures to open the circuit
    print("\n--- Simulating Failures ---")
    for i in range(5):
        try:
            print(f"Attempt {i+1}: Calling service (expect failure)")
            result = await protected_service_call(succeed=False)
            print(f"Result: {result}")
        except CircuitBreakerOpenException as e:
            print(f"Caught exception: {e}")
        except Exception as e:
            print(f"Caught unexpected exception: {e}")
        await asyncio.sleep(0.1)

    # Circuit should be OPEN now
    print("\n--- Circuit should be OPEN ---")
    try:
        print("Attempt to call service while circuit is OPEN")
        await protected_service_call(succeed=True) # This call should be blocked
    except CircuitBreakerOpenException as e:
        print(f"Caught exception: {e}")
    except Exception as e:
        print(f"Caught unexpected exception: {e}")

    print(f"Current Circuit State: {cb.state}")

    # Wait for recovery timeout
    print(f"\n--- Waiting for {cb.recovery_timeout} seconds for recovery ---")
    await asyncio.sleep(cb.recovery_timeout + 1)

    # Circuit should be HALF_OPEN now, allow one test call
    print("\n--- Circuit should be HALF_OPEN ---")
    try:
        print("Attempt to call service while circuit is HALF_OPEN (expect success to close)")
        result = await protected_service_call(succeed=True)
        print(f"Result: {result}")
    except CircuitBreakerOpenException as e:
        print(f"Caught exception: {e}")
    except Exception as e:
        print(f"Caught unexpected exception: {e}")

    print(f"Current Circuit State: {cb.state}")

    # Simulate another failure in HALF_OPEN state
    print("\n--- Simulating failure in HALF_OPEN ---")
    cb_reopen = CircuitBreaker(failure_threshold=3, recovery_timeout=10, detection_interval=5)
    protected_service_call_reopen = cb_reopen(unreliable_service_call)

    for i in range(3):
        try:
            await protected_service_call_reopen(succeed=False)
        except CircuitBreakerOpenException as e:
            print(f"Caught exception: {e}")
        except Exception as e:
            print(f"Caught unexpected exception: {e}")
        await asyncio.sleep(0.1)

    print(f"Current Circuit State (after re-open test): {cb_reopen.state}")

    print("\n--- Circuit Breaker Testing Complete ---")

if __name__ == "__main__":
    asyncio.run(main())