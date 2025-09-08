"""
Facade for the LLM service providing a simple interface.

This module provides a high-level interface that maintains backward
compatibility with the original call_llm_api function.
"""

import logging
from typing import Dict, Any, Optional

from .client import LLMClient
from .config import LLMConfig, get_config
from .exceptions import LLMServiceError

logger = logging.getLogger(__name__)


class LLMService:
    """High-level service for LLM operations."""
    
    def __init__(self, config: Optional[LLMConfig] = None):
        """
        Initialize the LLM service.
        
        Args:
            config: Optional LLM configuration. If None, loads from environment.
        """
        self.config = config or get_config()
        self.client = LLMClient(self.config)
    
    def generate_forecast(
        self, 
        prompt: str, 
        product_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate a forecast using the LLM API.
        
        This method provides the same interface as the original call_llm_api
        function for backward compatibility.
        
        Args:
            prompt: The prompt for the LLM.
            product_details: Product information dictionary.
            
        Returns:
            Dict[str, Any]: Forecast data in the expected format.
        """
        try:
            parsed_response = self.client.generate_forecast(prompt, product_details)
            return parsed_response.forecast_data
        except Exception as e:
            logger.error("LLM service error: %s", str(e))
            raise LLMServiceError(f"Failed to generate forecast: {str(e)}") from e
    
    def generate_forecast_with_raw(
        self, 
        prompt: str, 
        product_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate a forecast with both parsed data and raw response.
        
        Args:
            prompt: The prompt for the LLM.
            product_details: Product information dictionary.
            
        Returns:
            Dict[str, Any]: Dictionary containing 'forecast_data' and 'raw_response'.
        """
        try:
            parsed_response = self.client.generate_forecast(prompt, product_details)
            return {
                'forecast_data': parsed_response.forecast_data,
                'raw_response': parsed_response.raw_response,
                'response_format': parsed_response.response_format,
                'parsing_method': parsed_response.parsing_method
            }
        except Exception as e:
            logger.error("LLM service error: %s", str(e))
            raise LLMServiceError(f"Failed to generate forecast: {str(e)}") from e
    
    def health_check(self) -> bool:
        """
        Check if the LLM service is healthy.
        
        Returns:
            bool: True if the service is operational.
        """
        return self.client.health_check()


# Global service instance for backward compatibility
_service_instance: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """
    Get the global LLM service instance.
    
    Returns:
        LLMService: The service instance.
    """
    global _service_instance
    if _service_instance is None:
        _service_instance = LLMService()
    return _service_instance


def call_llm_api(prompt: str, product_details: Dict[str, Any]) -> Dict[str, Any]:
    """
    Backward-compatible function that provides the same interface as the original.
    
    This function maintains the exact same signature and behavior as the original
    call_llm_api function, but uses the refactored service internally.
    
    Args:
        prompt: The prompt string for the LLM.
        product_details: A dictionary containing product information.
                         Expected keys: 'category', 'goods_name', 'city', 'price',
                                       'discount', 'shop_name'.
    
    Returns:
        dict: A Python dictionary representing the LLM API response.
    """
    service = get_llm_service()
    return service.generate_forecast(prompt, product_details)


def call_llm_api_with_raw(prompt: str, product_details: Dict[str, Any]) -> Dict[str, Any]:
    """
    Enhanced function that returns both parsed data and raw response.
    
    Args:
        prompt: The prompt string for the LLM.
        product_details: A dictionary containing product information.
    
    Returns:
        dict: A dictionary containing 'forecast_data' and 'raw_response'.
    """
    service = get_llm_service()
    return service.generate_forecast_with_raw(prompt, product_details)


def reload_llm_service(config: Optional[LLMConfig] = None) -> LLMService:
    """
    Reload the LLM service with new configuration.
    
    Args:
        config: New configuration to use. If None, reloads from environment.
        
    Returns:
        LLMService: The new service instance.
    """
    global _service_instance
    _service_instance = LLMService(config)
    return _service_instance