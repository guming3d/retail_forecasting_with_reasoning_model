"""
Configuration management for LLM API services.

This module handles configuration loading and validation for Azure OpenAI API calls.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv


@dataclass
class LLMConfig:
    """Configuration for LLM API calls."""
    
    # Azure OpenAI settings
    azure_endpoint: str
    api_key: str
    api_version: str
    deployment: str
    
    # Retry settings
    max_retries: int = 5
    initial_retry_delay: float = 2.0
    max_retry_delay: float = 60.0
    retry_exponential_base: float = 2.0
    
    # Request settings
    max_output_tokens: int = 100000
    timeout_seconds: float = 300.0
    
    # Reasoning settings
    reasoning_effort: str = "high"
    reasoning_summary: str = "detailed"

    def __post_init__(self):
        """Validate configuration after initialization."""
        self._validate_required_fields()
        self._validate_numeric_fields()
    
    def _validate_required_fields(self) -> None:
        """Validate that all required fields are present and non-empty."""
        required_fields = [
            ('azure_endpoint', self.azure_endpoint),
            ('api_key', self.api_key),
            ('api_version', self.api_version),
            ('deployment', self.deployment)
        ]
        
        missing_fields = []
        for field_name, field_value in required_fields:
            if not field_value or not field_value.strip():
                missing_fields.append(field_name)
        
        if missing_fields:
            raise ValueError(
                f"Missing or empty required configuration fields: {', '.join(missing_fields)}"
            )
    
    def _validate_numeric_fields(self) -> None:
        """Validate numeric configuration fields."""
        if self.max_retries < 1:
            raise ValueError("max_retries must be at least 1")
        
        if self.initial_retry_delay <= 0:
            raise ValueError("initial_retry_delay must be positive")
        
        if self.max_output_tokens < 1:
            raise ValueError("max_output_tokens must be at least 1")
        
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")


class ConfigLoader:
    """Loads configuration from environment variables and .env files."""
    
    def __init__(self, env_file_path: Optional[Path] = None):
        """
        Initialize the configuration loader.
        
        Args:
            env_file_path: Path to .env file. If None, uses default location.
        """
        self.env_file_path = env_file_path or self._get_default_env_path()
    
    def _get_default_env_path(self) -> Path:
        """Get the default .env file path."""
        # Look for .env file in the project root
        current_dir = Path(__file__).parent
        while current_dir.parent != current_dir:  # Stop at filesystem root
            env_file = current_dir / '.env'
            if env_file.exists():
                return env_file
            current_dir = current_dir.parent
        
        # If not found, use the forecasting system directory
        return Path(__file__).parent.parent.parent / '.env'
    
    def load_config(self) -> LLMConfig:
        """
        Load configuration from environment variables.
        
        Returns:
            LLMConfig: Loaded and validated configuration.
            
        Raises:
            ValueError: If required configuration is missing or invalid.
            FileNotFoundError: If .env file is specified but not found.
        """
        # Load environment variables from .env file
        if self.env_file_path.exists():
            load_dotenv(self.env_file_path, override=True)
        
        # Load configuration from environment variables
        config = LLMConfig(
            azure_endpoint=os.getenv('AZURE_OPENAI_ENDPOINT', ''),
            api_key=os.getenv('AZURE_OPENAI_API_KEY', ''),
            api_version=os.getenv('AZURE_OPENAI_API_VERSION', ''),
            deployment=os.getenv('AZURE_OPENAI_DEPLOYMENT', ''),
            
            # Optional settings with defaults
            max_retries=int(os.getenv('LLM_MAX_RETRIES', '5')),
            initial_retry_delay=float(os.getenv('LLM_INITIAL_RETRY_DELAY', '2.0')),
            max_retry_delay=float(os.getenv('LLM_MAX_RETRY_DELAY', '60.0')),
            retry_exponential_base=float(os.getenv('LLM_RETRY_EXPONENTIAL_BASE', '2.0')),
            
            max_output_tokens=int(os.getenv('LLM_MAX_OUTPUT_TOKENS', '100000')),
            timeout_seconds=float(os.getenv('LLM_TIMEOUT_SECONDS', '300.0')),
            
            reasoning_effort=os.getenv('LLM_REASONING_EFFORT', 'high'),
            reasoning_summary=os.getenv('LLM_REASONING_SUMMARY', 'detailed')
        )
        
        return config


# Global config instance for easy access
_config_loader = ConfigLoader()
_config_instance: Optional[LLMConfig] = None


def get_config() -> LLMConfig:
    """
    Get the global LLM configuration instance.
    
    Returns:
        LLMConfig: The configuration instance.
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = _config_loader.load_config()
    return _config_instance


def reload_config(env_file_path: Optional[Path] = None) -> LLMConfig:
    """
    Reload configuration, optionally from a different .env file.
    
    Args:
        env_file_path: Path to .env file. If None, uses default location.
        
    Returns:
        LLMConfig: The reloaded configuration instance.
    """
    global _config_instance, _config_loader
    _config_loader = ConfigLoader(env_file_path)
    _config_instance = _config_loader.load_config()
    return _config_instance