"""
Custom exceptions for LLM service operations.

This module defines specific exception types for different error scenarios
in LLM API interactions.
"""

from typing import Optional, Dict, Any


class LLMServiceError(Exception):
    """Base exception for all LLM service errors."""
    
    def __init__(self, message: str, error_code: Optional[str] = None, context: Optional[Dict[str, Any]] = None):
        """
        Initialize LLM service error.
        
        Args:
            message: Human-readable error message.
            error_code: Optional error code for programmatic handling.
            context: Optional additional context information.
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.context = context or {}


class ConfigurationError(LLMServiceError):
    """Raised when configuration is invalid or missing."""
    
    def __init__(self, message: str, missing_fields: Optional[list] = None):
        super().__init__(message, error_code="CONFIGURATION_ERROR")
        self.missing_fields = missing_fields or []


class APIConnectionError(LLMServiceError):
    """Raised when unable to connect to the API."""
    
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message, error_code="API_CONNECTION_ERROR")
        self.status_code = status_code


class APIRateLimitError(LLMServiceError):
    """Raised when API rate limit is exceeded."""
    
    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message, error_code="API_RATE_LIMIT_ERROR")
        self.retry_after = retry_after


class APIServerError(LLMServiceError):
    """Raised when API server returns an error."""
    
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message, error_code="API_SERVER_ERROR")
        self.status_code = status_code


class APITimeoutError(LLMServiceError):
    """Raised when API request times out."""
    
    def __init__(self, message: str, timeout_duration: Optional[float] = None):
        super().__init__(message, error_code="API_TIMEOUT_ERROR")
        self.timeout_duration = timeout_duration


class ResponseParsingError(LLMServiceError):
    """Raised when unable to parse API response."""
    
    def __init__(self, message: str, raw_response: Optional[str] = None):
        super().__init__(message, error_code="RESPONSE_PARSING_ERROR")
        self.raw_response = raw_response


class InvalidResponseFormatError(LLMServiceError):
    """Raised when API response format is unexpected."""
    
    def __init__(self, message: str, expected_format: Optional[str] = None, actual_format: Optional[str] = None):
        super().__init__(message, error_code="INVALID_RESPONSE_FORMAT_ERROR")
        self.expected_format = expected_format
        self.actual_format = actual_format


class RetryExhaustedError(LLMServiceError):
    """Raised when all retry attempts have been exhausted."""
    
    def __init__(self, message: str, attempts: int, last_error: Optional[Exception] = None):
        super().__init__(message, error_code="RETRY_EXHAUSTED_ERROR")
        self.attempts = attempts
        self.last_error = last_error


# Error classification helpers
def classify_error(error: Exception) -> str:
    """
    Classify an error to determine if it's retryable.
    
    Args:
        error: The exception to classify.
        
    Returns:
        str: 'retryable', 'non_retryable', or 'rate_limit'
    """
    error_msg = str(error).lower()
    
    # Rate limit errors
    if ('429' in error_msg or 
        'rate limit' in error_msg or 
        'too many requests' in error_msg):
        return 'rate_limit'
    
    # Retryable errors (server/network issues)
    retryable_indicators = [
        '500', '502', '503', '504',
        'server error', 'gateway timeout', 'internal server error',
        'timeout', 'stream timeout', 'connection', 'network',
        'dns', 'ssl', 'httpstatuserror', 'httpx'
    ]
    
    if any(indicator in error_msg for indicator in retryable_indicators):
        return 'retryable'
    
    # Non-retryable errors (client errors, authentication, etc.)
    return 'non_retryable'


def is_retryable_error(error: Exception) -> bool:
    """
    Check if an error is retryable.
    
    Args:
        error: The exception to check.
        
    Returns:
        bool: True if the error is retryable.
    """
    classification = classify_error(error)
    return classification in ['retryable', 'rate_limit']