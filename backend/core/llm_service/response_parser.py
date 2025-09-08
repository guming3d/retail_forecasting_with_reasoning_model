"""
Response parsing utilities for different LLM API formats.

This module handles parsing responses from various LLM API formats
and extracts forecast data in a standardized way.
"""

import json
import logging
import ast
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass

from .exceptions import ResponseParsingError, InvalidResponseFormatError

logger = logging.getLogger(__name__)


@dataclass
class ParsedResponse:
    """Container for parsed LLM response data."""
    
    forecast_data: Dict[str, Any]
    raw_response: str
    response_format: str
    parsing_method: str
    
    def is_valid_forecast(self) -> bool:
        """Check if the parsed forecast data is valid."""
        if not isinstance(self.forecast_data, dict):
            logger.warning(f"Forecast data is not a dict, got: {type(self.forecast_data)}")
            return False
        
        # Check for required fields in forecast format
        required_fields = ['goods_code', 'goods_name', 'forecast']
        missing_fields = [field for field in required_fields if field not in self.forecast_data]
        
        if missing_fields:
            logger.warning(f"Missing required fields in forecast data: {missing_fields}")
            logger.warning(f"Available fields: {list(self.forecast_data.keys())}")
            logger.debug(f"Forecast data structure: {self.forecast_data}")
            return False
        
        return True


class ResponseParser(ABC):
    """Abstract base class for response parsers."""
    
    @abstractmethod
    def can_parse(self, response: Any) -> bool:
        """
        Check if this parser can handle the given response.
        
        Args:
            response: The response object to check.
            
        Returns:
            bool: True if this parser can handle the response.
        """
        pass
    
    @abstractmethod
    def parse(self, response: Any) -> ParsedResponse:
        """
        Parse the response and extract forecast data.
        
        Args:
            response: The response object to parse.
            
        Returns:
            ParsedResponse: Parsed response data.
            
        Raises:
            ResponseParsingError: If parsing fails.
        """
        pass


class ResponsesAPIParser(ResponseParser):
    """Parser for Azure OpenAI Responses API format."""
    
    def can_parse(self, response: Any) -> bool:
        """Check if response is in Responses API format."""
        if not hasattr(response, 'model_dump_json'):
            return False
        
        try:
            response_dict = json.loads(response.model_dump_json())
            return "output" in response_dict and isinstance(response_dict["output"], list)
        except (json.JSONDecodeError, AttributeError):
            return False
    
    def parse(self, response: Any) -> ParsedResponse:
        """Parse Responses API format."""
        try:
            response_str = response.model_dump_json()
            response_dict = json.loads(response_str)
            
            # Navigate the Responses API structure
            forecast_data = None
            
            if "output" in response_dict and isinstance(response_dict["output"], list):
                for output_item in response_dict["output"]:
                    if output_item.get("type") == "message" and "content" in output_item:
                        for content_item in output_item.get("content", []):
                            if content_item.get("type") == "output_text" and "text" in content_item:
                                text_content = content_item["text"]
                                
                                # Try to parse as JSON first
                                try:
                                    forecast_data = json.loads(text_content)
                                    logger.info("Successfully parsed forecast from Responses API as JSON")
                                    break
                                except json.JSONDecodeError as e:
                                    logger.debug(f"Text content is not valid JSON: {str(e)}")
                                    logger.debug(f"Text content preview: {text_content[:200]}...")
                                    
                                    # Try to parse as Python literal (dict/list string)
                                    try:
                                        forecast_data = ast.literal_eval(text_content)
                                        logger.info("Successfully parsed forecast from Responses API as Python literal")
                                        break
                                    except (ValueError, SyntaxError) as literal_error:
                                        logger.debug(f"Text content is not valid Python literal: {str(literal_error)}")
                                        
                                        # Try to extract JSON from text
                                        forecast_data = self._extract_json_from_text(text_content)
                                        if forecast_data:
                                            logger.info("Extracted JSON from Responses API text content")
                                            break
                                        else:
                                            logger.warning("Failed to extract JSON from text content")
                    
                    if forecast_data:
                        break
            
            if not forecast_data:
                # Log detailed response structure for debugging
                logger.error("Failed to extract forecast data from Responses API response")
                logger.error("Raw response structure:")
                logger.error(f"Response keys: {list(response_dict.keys())}")
                
                if "output" in response_dict:
                    logger.error(f"Output length: {len(response_dict['output'])}")
                    for i, output_item in enumerate(response_dict["output"]):
                        logger.error(f"Output item {i}: type={output_item.get('type')}, keys={list(output_item.keys())}")
                        if "content" in output_item:
                            logger.error(f"Content items: {len(output_item['content'])}")
                            for j, content_item in enumerate(output_item["content"]):
                                logger.error(f"Content item {j}: type={content_item.get('type')}, keys={list(content_item.keys())}")
                                if content_item.get("type") == "output_text" and "text" in content_item:
                                    text_preview = content_item["text"][:200] + "..." if len(content_item["text"]) > 200 else content_item["text"]
                                    logger.error(f"Text content preview: {text_preview}")
                
                # Log the full raw response for complete debugging
                logger.error("Full raw response:")
                logger.error(response_str)
                
                raise ResponseParsingError(
                    "Could not extract forecast data from Responses API response",
                    raw_response=response_str
                )
            
            return ParsedResponse(
                forecast_data=forecast_data,
                raw_response=response_str,
                response_format="responses_api",
                parsing_method="structured_extraction"
            )
            
        except Exception as e:
            if isinstance(e, ResponseParsingError):
                raise
            raise ResponseParsingError(f"Error parsing Responses API response: {str(e)}")
    
    def _extract_json_from_text(self, text: str) -> Optional[Dict[str, Any]]:
        """Extract JSON or Python literal content from text."""
        logger.debug(f"Attempting to extract structured data from text (length: {len(text)})")
        
        if '{' in text and '}' in text:
            json_start = text.find('{')
            json_end = text.rfind('}') + 1
            structured_text = text[json_start:json_end]
            
            logger.debug(f"Extracted structured data candidate: {structured_text[:100]}...")
            
            # Try JSON first
            try:
                result = json.loads(structured_text)
                logger.debug("Successfully extracted JSON from text")
                return result
            except json.JSONDecodeError as json_error:
                logger.debug(f"Not valid JSON: {str(json_error)}")
                
                # Try Python literal evaluation
                try:
                    result = ast.literal_eval(structured_text)
                    logger.debug("Successfully extracted Python literal from text")
                    return result
                except (ValueError, SyntaxError) as literal_error:
                    logger.warning(f"Failed to extract structured data from text: JSON error: {str(json_error)}, Literal error: {str(literal_error)}")
                    logger.warning(f"Attempted to parse: {structured_text[:200]}...")
        else:
            logger.warning("No structured data braces found in text content")
        
        return None


class CompletionsAPIParser(ResponseParser):
    """Parser for Azure OpenAI Completions API format."""
    
    def can_parse(self, response: Any) -> bool:
        """Check if response is in Completions API format."""
        return hasattr(response, 'choices') and len(response.choices) > 0
    
    def parse(self, response: Any) -> ParsedResponse:
        """Parse Completions API format."""
        try:
            text = response.choices[0].text.strip()
            response_str = str(response)
            
            # Try to parse the entire text as JSON
            try:
                forecast_data = json.loads(text)
                parsing_method = "direct_json_parse"
            except json.JSONDecodeError:
                # Try to extract JSON from text
                forecast_data = self._extract_json_from_text(text)
                if forecast_data:
                    parsing_method = "json_extraction"
                else:
                    raise ResponseParsingError(
                        "Could not extract valid JSON from Completions API response",
                        raw_response=text
                    )
            
            return ParsedResponse(
                forecast_data=forecast_data,
                raw_response=response_str,
                response_format="completions_api",
                parsing_method=parsing_method
            )
            
        except Exception as e:
            if isinstance(e, ResponseParsingError):
                raise
            raise ResponseParsingError(f"Error parsing Completions API response: {str(e)}")
    
    def _extract_json_from_text(self, text: str) -> Optional[Dict[str, Any]]:
        """Extract JSON content from text."""
        if '{' in text and '}' in text:
            json_start = text.find('{')
            json_end = text.rfind('}') + 1
            json_text = text[json_start:json_end]
            
            try:
                return json.loads(json_text)
            except json.JSONDecodeError:
                logger.warning("Failed to extract JSON from Completions text")
        
        return None


class GenericJSONParser(ResponseParser):
    """Generic parser for JSON-like responses."""
    
    def can_parse(self, response: Any) -> bool:
        """Check if response can be converted to JSON."""
        try:
            if isinstance(response, dict):
                return True
            
            if hasattr(response, 'model_dump_json'):
                json.loads(response.model_dump_json())
                return True
            
            if isinstance(response, str):
                json.loads(response)
                return True
            
        except (json.JSONDecodeError, AttributeError):
            pass
        
        return False
    
    def parse(self, response: Any) -> ParsedResponse:
        """Parse generic JSON response."""
        try:
            if isinstance(response, dict):
                forecast_data = response
                response_str = json.dumps(response, ensure_ascii=False)
            elif hasattr(response, 'model_dump_json'):
                response_str = response.model_dump_json()
                forecast_data = json.loads(response_str)
            elif isinstance(response, str):
                response_str = response
                forecast_data = json.loads(response)
            else:
                raise ResponseParsingError(f"Unsupported response type: {type(response)}")
            
            # Try to extract JSON from anywhere in the response
            if not self._is_forecast_format(forecast_data):
                extracted = self._extract_json_from_anywhere(response_str)
                if extracted and self._is_forecast_format(extracted):
                    forecast_data = extracted
            
            return ParsedResponse(
                forecast_data=forecast_data,
                raw_response=response_str,
                response_format="generic_json",
                parsing_method="direct_conversion"
            )
            
        except Exception as e:
            if isinstance(e, ResponseParsingError):
                raise
            raise ResponseParsingError(f"Error parsing generic JSON response: {str(e)}")
    
    def _is_forecast_format(self, data: Any) -> bool:
        """Check if data is in expected forecast format."""
        if not isinstance(data, dict):
            return False
        return 'forecast' in data or 'goods_code' in data
    
    def _extract_json_from_anywhere(self, text: str) -> Optional[Dict[str, Any]]:
        """Try to find and extract JSON from anywhere in the text."""
        if '{' in text and '}' in text:
            json_start = text.find('{')
            json_end = text.rfind('}') + 1
            json_text = text[json_start:json_end]
            
            try:
                return json.loads(json_text)
            except json.JSONDecodeError:
                pass
        
        return None


class ResponseParserFactory:
    """Factory for creating appropriate response parsers."""
    
    def __init__(self):
        """Initialize the parser factory with available parsers."""
        self.parsers = [
            ResponsesAPIParser(),
            CompletionsAPIParser(),
            GenericJSONParser()  # Always last as fallback
        ]
    
    def parse_response(self, response: Any) -> ParsedResponse:
        """
        Parse response using the appropriate parser.
        
        Args:
            response: The response object to parse.
            
        Returns:
            ParsedResponse: Parsed response data.
            
        Raises:
            InvalidResponseFormatError: If no parser can handle the response.
        """
        for parser in self.parsers:
            if parser.can_parse(response):
                logger.debug(f"Using {parser.__class__.__name__} to parse response")
                return parser.parse(response)
        
        # If no parser can handle the response
        response_type = type(response).__name__
        raise InvalidResponseFormatError(
            f"No parser available for response type: {response_type}",
            expected_format="responses_api, completions_api, or generic_json",
            actual_format=response_type
        )