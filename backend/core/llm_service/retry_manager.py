"""
Retry management for LLM API calls.

This module provides sophisticated retry logic with exponential backoff,
jitter, and intelligent error classification.
"""

import time
import random
import logging
from typing import Callable, TypeVar, Any, Optional
from dataclasses import dataclass

from .config import LLMConfig
from .exceptions import (
    RetryExhaustedError, 
    APIRateLimitError, 
    classify_error,
    is_retryable_error
)

logger = logging.getLogger(__name__)

T = TypeVar('T')


@dataclass
class RetryState:
    """Tracks the state of retry attempts."""
    
    attempt: int
    total_attempts: int
    last_error: Optional[Exception]
    total_delay: float
    next_delay: float


class RetryManager:
    """Manages retry logic with exponential backoff and jitter."""
    
    def __init__(self, config: LLMConfig):
        """
        Initialize retry manager.
        
        Args:
            config: LLM configuration containing retry settings.
        """
        self.config = config
        self.logger = logger
    
    def execute_with_retry(
        self, 
        func: Callable[[], T], 
        operation_name: str = "API call"
    ) -> T:
        """
        Execute a function with retry logic.
        
        Args:
            func: Function to execute (should be a no-argument callable).
            operation_name: Name of the operation for logging.
            
        Returns:
            T: Result of the function call.
            
        Raises:
            RetryExhaustedError: If all retry attempts are exhausted.
        """
        last_error = None
        total_delay = 0.0
        
        for attempt in range(1, self.config.max_retries + 1):
            retry_state = RetryState(
                attempt=attempt,
                total_attempts=self.config.max_retries,
                last_error=last_error,
                total_delay=total_delay,
                next_delay=0.0
            )
            
            try:
                self.logger.debug(f"{operation_name} attempt {attempt}/{self.config.max_retries}")
                result = func()
                
                if attempt > 1:
                    self.logger.info(
                        f"{operation_name} succeeded on attempt {attempt} "
                        f"after {total_delay:.2f}s total delay"
                    )
                
                return result
                
            except Exception as error:
                last_error = error
                
                # Check if we should retry
                if not self._should_retry(error, retry_state):
                    self.logger.error(f"{operation_name} failed with non-retryable error: {error}")
                    raise error
                
                # If this is the last attempt, don't delay
                if attempt == self.config.max_retries:
                    break
                
                # Calculate delay and sleep
                delay = self._calculate_delay(attempt, error)
                retry_state.next_delay = delay
                total_delay += delay
                
                self._log_retry_attempt(operation_name, retry_state, error)
                time.sleep(delay)
        
        # All retries exhausted
        raise RetryExhaustedError(
            f"{operation_name} failed after {self.config.max_retries} attempts. "
            f"Last error: {last_error}",
            attempts=self.config.max_retries,
            last_error=last_error
        )
    
    def _should_retry(self, error: Exception, state: RetryState) -> bool:
        """
        Determine if an error should trigger a retry.
        
        Args:
            error: The exception that occurred.
            state: Current retry state.
            
        Returns:
            bool: True if the error is retryable.
        """
        if state.attempt >= self.config.max_retries:
            return False
        
        return is_retryable_error(error)
    
    def _calculate_delay(self, attempt: int, error: Exception) -> float:
        """
        Calculate the delay before the next retry attempt.
        
        Args:
            attempt: Current attempt number (1-indexed).
            error: The exception that triggered the retry.
            
        Returns:
            float: Delay in seconds.
        """
        error_classification = classify_error(error)
        
        # Base delay with exponential backoff
        base_delay = self.config.initial_retry_delay * (
            self.config.retry_exponential_base ** (attempt - 1)
        )
        
        # Apply different strategies based on error type
        if error_classification == 'rate_limit':
            # For rate limits, use longer delays
            base_delay *= 2.0
            
            # Check if the error provides a retry-after hint
            if hasattr(error, 'retry_after') and error.retry_after:
                base_delay = max(base_delay, error.retry_after)
        
        # Cap the delay
        base_delay = min(base_delay, self.config.max_retry_delay)
        
        # Add jitter to avoid thundering herd
        jitter = random.uniform(0, base_delay * 0.1)  # 10% jitter
        
        return base_delay + jitter
    
    def _log_retry_attempt(
        self, 
        operation_name: str, 
        state: RetryState, 
        error: Exception
    ) -> None:
        """
        Log retry attempt information.
        
        Args:
            operation_name: Name of the operation being retried.
            state: Current retry state.
            error: The exception that triggered the retry.
        """
        error_type = classify_error(error)
        
        self.logger.warning(
            f"{operation_name} failed (attempt {state.attempt}/{state.total_attempts}): "
            f"{str(error)} [Error type: {error_type}]. "
            f"Retrying in {state.next_delay:.2f} seconds..."
        )
        
        # Log additional context for debugging
        self.logger.debug(
            f"Retry context - Total delay so far: {state.total_delay:.2f}s, "
            f"Error classification: {error_type}"
        )


class AsyncRetryManager:
    """Async version of RetryManager for future async support."""
    
    def __init__(self, config: LLMConfig):
        """
        Initialize async retry manager.
        
        Args:
            config: LLM configuration containing retry settings.
        """
        self.config = config
        self.logger = logger
    
    async def execute_with_retry(
        self, 
        func: Callable[[], Any], 
        operation_name: str = "Async API call"
    ) -> Any:
        """
        Execute an async function with retry logic.
        
        Note: This is a placeholder for future async implementation.
        Currently delegates to the sync version.
        
        Args:
            func: Async function to execute.
            operation_name: Name of the operation for logging.
            
        Returns:
            Result of the function call.
        """
        # For now, delegate to sync retry manager
        # In future, implement proper async retry with asyncio.sleep
        sync_manager = RetryManager(self.config)
        return sync_manager.execute_with_retry(func, operation_name)