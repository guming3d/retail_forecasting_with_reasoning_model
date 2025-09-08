"""
LLM client for making API calls to Azure OpenAI.

This module provides a clean, maintainable interface for interacting
with Azure OpenAI services.
"""

import logging
from typing import Dict, Any, Optional
from openai import AzureOpenAI

from .config import LLMConfig, get_config
from .exceptions import (
    ConfigurationError,
    APIConnectionError, 
    APITimeoutError,
    LLMServiceError
)
from .retry_manager import RetryManager
from .response_parser import ResponseParserFactory, ParsedResponse

logger = logging.getLogger(__name__)


class LLMClient:
    """Client for making LLM API calls with robust error handling and retry logic."""
    
    def __init__(self, config: Optional[LLMConfig] = None):
        """
        Initialize the LLM client.
        
        Args:
            config: LLM configuration. If None, loads from environment.
        """
        self.config = config or get_config()
        self.retry_manager = RetryManager(self.config)
        self.parser_factory = ResponseParserFactory()
        self._client: Optional[AzureOpenAI] = None
    
    @property
    def client(self) -> AzureOpenAI:
        """Lazy-initialized Azure OpenAI client."""
        if self._client is None:
            try:
                self._client = AzureOpenAI(
                    api_version=self.config.api_version,
                    azure_endpoint=self.config.azure_endpoint,
                    api_key=self.config.api_key,
                    timeout=self.config.timeout_seconds
                )
                logger.debug("Azure OpenAI client initialized successfully")
            except Exception as e:
                raise ConfigurationError(f"Failed to initialize Azure OpenAI client: {str(e)}")
        
        return self._client
    
    def generate_forecast(
        self, 
        prompt: str, 
        product_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate forecast using LLM API.
        
        Args:
            prompt: The prompt for the LLM.
            product_details: Product information for context.
            
        Returns:
            Dict[str, Any]: Parsed forecast data.
            
        Raises:
            LLMServiceError: If the API call fails after all retries.
        """
        # Log the request
        self._log_request(prompt, product_details)
        
        # Make API call with retry logic
        parsed_response = self.retry_manager.execute_with_retry(
            lambda: self._make_api_call(prompt),
            operation_name="LLM forecast generation"
        )
        
        # Log successful response
        self._log_response(parsed_response, product_details)
        
        return parsed_response
    
    def _make_api_call(self, prompt: str) -> ParsedResponse:
        """
        Make the actual API call and parse response.
        
        Args:
            prompt: The prompt for the LLM.
            
        Returns:
            ParsedResponse: Parsed response data.
            
        Raises:
            Various API exceptions that will be handled by retry logic.
        """
        try:
            logger.info(f"Calling Azure OpenAI API with deployment: {self.config.deployment}")
            
            # Try the newer responses API first
            try:
                response = self.client.responses.create(
                    input=prompt,
                    model=self.config.deployment,
                    max_output_tokens=self.config.max_output_tokens,
                    reasoning={
                        "effort": self.config.reasoning_effort,
                        "summary": self.config.reasoning_summary,
                    }
                )
                logger.debug("Successfully called responses API")
                
            except AttributeError:
                # Fallback to completions API if responses API is not available
                logger.debug("Responses API not available, falling back to completions")
                response = self.client.completions.create(
                    model=self.config.deployment,
                    prompt=prompt,
                    max_tokens=self.config.max_output_tokens
                )
            
            # Parse the response
            try:
                parsed_response = self.parser_factory.parse_response(response)
                
                if not parsed_response.is_valid_forecast():
                    logger.warning("Parsed response does not contain valid forecast data")
                
                return parsed_response
                
            except Exception as parse_error:
                # Log raw response for debugging when parsing fails
                logger.error(f"Failed to parse API response: {str(parse_error)}")
                
                try:
                    if hasattr(response, 'model_dump_json'):
                        raw_response = response.model_dump_json()
                        logger.error("Raw API response that failed to parse:")
                        logger.error(raw_response)
                    else:
                        logger.error(f"Response type: {type(response)}")
                        logger.error(f"Response: {str(response)}")
                except Exception as log_error:
                    logger.error(f"Could not log raw response: {str(log_error)}")
                
                # Re-raise the parsing error
                raise parse_error
            
        except Exception as e:
            # Re-raise as appropriate exception type
            error_msg = str(e).lower()
            
            if 'timeout' in error_msg:
                raise APITimeoutError(f"API request timed out: {str(e)}")
            elif any(code in error_msg for code in ['400', '401', '403']):
                raise APIConnectionError(f"API authentication/authorization error: {str(e)}")
            else:
                # Let retry manager classify and handle other errors
                raise e
    
    def _log_request(self, prompt: str, product_details: Dict[str, Any]) -> None:
        """Log API request details."""
        # Import here to avoid circular dependency
        from forecasting_system import log_prompt_response
        
        context = {
            'type': 'api_request',
            'deployment': self.config.deployment,
            'product': product_details.get('goods_name', 'Unknown'),
            'goods_code': product_details.get('goods_code', 'Unknown')
        }
        
        log_prompt_response(
            prompt=prompt,
            response="<Request logged, awaiting response>",
            context=context
        )
    
    def _log_response(
        self, 
        parsed_response: ParsedResponse, 
        product_details: Dict[str, Any]
    ) -> None:
        """Log successful API response."""
        # Import here to avoid circular dependency
        from forecasting_system import log_prompt_response
        
        context = {
            'type': 'api_response_success',
            'format': parsed_response.response_format,
            'parsing_method': parsed_response.parsing_method,
            'deployment': self.config.deployment,
            'product': product_details.get('goods_name', 'Unknown'),
            'goods_code': product_details.get('goods_code', 'Unknown')
        }
        
        log_prompt_response(
            prompt="<Previous request prompt>",
            response=parsed_response.raw_response,
            context=context
        )
        
        # Also log the extracted forecast data
        if hasattr(logging.getLogger('prompt_response_logger'), 'info'):
            import json
            prompt_logger = logging.getLogger('prompt_response_logger')
            prompt_logger.info(
                "EXTRACTED FORECAST:\n" + "-" * 40 + "\n" + 
                json.dumps(parsed_response.forecast_data, ensure_ascii=False, indent=2) + 
                "\n" + "-" * 40
            )
    
    def health_check(self) -> bool:
        """
        Perform a health check of the LLM service.
        
        Returns:
            bool: True if the service is healthy.
        """
        try:
            # Simple test call
            test_prompt = "Say 'Hello' in JSON format: {\"message\": \"Hello\"}"
            self._make_api_call(test_prompt)
            logger.info("LLM service health check passed")
            return True
            
        except Exception as e:
            logger.error(f"LLM service health check failed: {str(e)}")
            return False