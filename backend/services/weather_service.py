import requests
import logging
from datetime import datetime, timedelta
import time
from typing import Dict, List, Optional
import os
from pathlib import Path
import json

logger = logging.getLogger(__name__)

class WeatherService:
    """Service for fetching weather data from free weather APIs."""
    
    def __init__(self):
        """Initialize weather service with API configuration."""
        # Using Open-Meteo API (free, no API key required)
        self.base_url = "https://api.open-meteo.com/v1/forecast"
        self.archive_url = "https://archive-api.open-meteo.com/v1/archive"
        
        # City coordinates mapping (can be extended)
        self.city_coordinates = {
            "北京": {"latitude": 39.9042, "longitude": 116.4074},
            "北京城区": {"latitude": 39.9042, "longitude": 116.4074},
            "Beijing": {"latitude": 39.9042, "longitude": 116.4074},
            "上海": {"latitude": 31.2304, "longitude": 121.4737},
            "上海城区": {"latitude": 31.2304, "longitude": 121.4737},
            "Shanghai": {"latitude": 31.2304, "longitude": 121.4737},
            "广州": {"latitude": 23.1291, "longitude": 113.2644},
            "广州城区": {"latitude": 23.1291, "longitude": 113.2644},
            "Guangzhou": {"latitude": 23.1291, "longitude": 113.2644},
            "深圳": {"latitude": 22.5431, "longitude": 114.0579},
            "深圳城区": {"latitude": 22.5431, "longitude": 114.0579},
            "Shenzhen": {"latitude": 22.5431, "longitude": 114.0579},
            "成都": {"latitude": 30.5728, "longitude": 104.0668},
            "成都城区": {"latitude": 30.5728, "longitude": 104.0668},
            "Chengdu": {"latitude": 30.5728, "longitude": 104.0668},
            "杭州": {"latitude": 30.2741, "longitude": 120.1551},
            "杭州城区": {"latitude": 30.2741, "longitude": 120.1551},
            "Hangzhou": {"latitude": 30.2741, "longitude": 120.1551},
            "武汉": {"latitude": 30.5928, "longitude": 114.3055},
            "武汉城区": {"latitude": 30.5928, "longitude": 114.3055},
            "Wuhan": {"latitude": 30.5928, "longitude": 114.3055},
            "西安": {"latitude": 34.3416, "longitude": 108.9398},
            "西安城区": {"latitude": 34.3416, "longitude": 108.9398},
            "Xi'an": {"latitude": 34.3416, "longitude": 108.9398},
            "Xian": {"latitude": 34.3416, "longitude": 108.9398},
            "天津": {"latitude": 39.3434, "longitude": 117.3616},
            "天津城区": {"latitude": 39.3434, "longitude": 117.3616},
            "Tianjin": {"latitude": 39.3434, "longitude": 117.3616},
            "南京": {"latitude": 32.0603, "longitude": 118.7969},
            "南京城区": {"latitude": 32.0603, "longitude": 118.7969},
            "Nanjing": {"latitude": 32.0603, "longitude": 118.7969},
        }
        
        # Cache directory for weather data
        self.cache_dir = Path(__file__).parent / 'cache' / 'weather'
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def get_weather_forecast(self, city: str, start_date: str, end_date: str) -> List[Dict[str, any]]:
        """
        Get weather forecast for a city and date range.
        
        Args:
            city (str): City name in Chinese
            start_date (str): Start date in YYYY-MM-DD format
            end_date (str): End date in YYYY-MM-DD format
            
        Returns:
            List[Dict[str, any]]: List of daily weather data
        """
        # Check cache first
        cache_key = f"{city}_{start_date}_{end_date}"
        cached_data = self._get_cached_data(cache_key)
        if cached_data:
            logger.info("Using cached weather data for %s", city)
            return cached_data
        
        # Get coordinates for the city
        coords = self._get_city_coordinates(city)
        if not coords:
            logger.warning("No coordinates found for city: %s", city)
            return []
        
        try:
            # Determine if we need historical or forecast data
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            today = datetime.now().date()
            
            if start_dt.date() < today:
                # Use archive API for past dates
                weather_data = self._fetch_historical_weather(coords, start_date, end_date)
            else:
                # Use forecast API for future dates
                weather_data = self._fetch_forecast_weather(coords, start_date, end_date)
            
            # Cache the data
            if weather_data:
                self._cache_data(cache_key, weather_data)
            
            return weather_data
            
        except Exception as e:
            logger.error("Error fetching weather data: %s", str(e))
            return []
    
    def _get_city_coordinates(self, city: str) -> Optional[Dict[str, float]]:
        """Get coordinates for a city name."""
        # Try exact match first
        if city in self.city_coordinates:
            return self.city_coordinates[city]
        
        # Try partial match
        for city_key, coords in self.city_coordinates.items():
            if city in city_key or city_key in city:
                return coords
        
        return None
    
    def _fetch_forecast_weather(self, coords: Dict[str, float], start_date: str, end_date: str) -> List[Dict[str, any]]:
        """Fetch weather forecast from Open-Meteo API."""
        params = {
            "latitude": coords["latitude"],
            "longitude": coords["longitude"],
            "daily": ["temperature_2m_max", "temperature_2m_min", "precipitation_sum", "weathercode"],
            "timezone": "Asia/Shanghai",
            "start_date": start_date,
            "end_date": end_date
        }
        
        try:
            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Parse the response
            daily_data = []
            if "daily" in data:
                dates = data["daily"]["time"]
                max_temps = data["daily"]["temperature_2m_max"]
                min_temps = data["daily"]["temperature_2m_min"]
                precipitations = data["daily"]["precipitation_sum"]
                weather_codes = data["daily"]["weathercode"]
                
                for i in range(len(dates)):
                    daily_data.append({
                        "date": dates[i],
                        "max_temperature": max_temps[i],
                        "min_temperature": min_temps[i],
                        "precipitation": precipitations[i],
                        "weather_code": weather_codes[i],
                        "weather_description": self._get_weather_description(weather_codes[i])
                    })
            
            return daily_data
            
        except requests.RequestException as e:
            logger.error("Error fetching weather forecast: %s", str(e))
            return []
    
    def _fetch_historical_weather(self, coords: Dict[str, float], start_date: str, end_date: str) -> List[Dict[str, any]]:
        """Fetch historical weather from Open-Meteo Archive API."""
        params = {
            "latitude": coords["latitude"],
            "longitude": coords["longitude"],
            "daily": ["temperature_2m_max", "temperature_2m_min", "precipitation_sum", "weathercode"],
            "timezone": "Asia/Shanghai",
            "start_date": start_date,
            "end_date": end_date
        }
        
        try:
            response = requests.get(self.archive_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            # Parse the response (same format as forecast)
            daily_data = []
            if "daily" in data:
                dates = data["daily"]["time"]
                max_temps = data["daily"]["temperature_2m_max"]
                min_temps = data["daily"]["temperature_2m_min"]
                precipitations = data["daily"]["precipitation_sum"]
                weather_codes = data["daily"]["weathercode"]
                
                for i in range(len(dates)):
                    daily_data.append({
                        "date": dates[i],
                        "max_temperature": max_temps[i],
                        "min_temperature": min_temps[i],
                        "precipitation": precipitations[i],
                        "weather_code": weather_codes[i],
                        "weather_description": self._get_weather_description(weather_codes[i])
                    })
            
            return daily_data
            
        except requests.RequestException as e:
            logger.error("Error fetching historical weather: %s", str(e))
            return []
    
    def _get_weather_description(self, code: int) -> str:
        """Convert weather code to Chinese description."""
        weather_codes = {
            0: "晴天",
            1: "晴天",
            2: "多云",
            3: "阴天",
            45: "雾",
            48: "雾凇",
            51: "小雨",
            53: "中雨",
            55: "大雨",
            61: "小雨",
            63: "中雨",
            65: "大雨",
            71: "小雪",
            73: "中雪",
            75: "大雪",
            77: "雪粒",
            80: "阵雨",
            81: "阵雨",
            82: "暴雨",
            85: "阵雪",
            86: "暴雪",
            95: "雷阵雨",
            96: "冰雹",
            99: "冰雹"
        }
        return weather_codes.get(code, "未知")
    
    def _get_cached_data(self, cache_key: str) -> Optional[List[Dict[str, any]]]:
        """Get cached weather data if available and fresh."""
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        if cache_file.exists():
            # Check if cache is fresh (less than 24 hours old)
            cache_age = time.time() - cache_file.stat().st_mtime
            if cache_age < 86400:  # 24 hours
                try:
                    with open(cache_file, 'r', encoding='utf-8') as f:
                        return json.load(f)
                except Exception as e:
                    logger.warning("Error reading cache file: %s", str(e))
        
        return None
    
    def _cache_data(self, cache_key: str, data: List[Dict[str, any]]) -> None:
        """Cache weather data to file."""
        cache_file = self.cache_dir / f"{cache_key}.json"
        
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning("Error writing cache file: %s", str(e))

def format_weather_summary(weather_data: List[Dict[str, any]]) -> str:
    """
    Format weather data into a human-readable summary.
    
    Args:
        weather_data: List of daily weather data
        
    Returns:
        str: Formatted weather summary
    """
    if not weather_data:
        return "天气数据不可用"
    
    # Calculate statistics using the correct key names from weather service
    max_temps = [d['max_temperature'] for d in weather_data if d.get('max_temperature') is not None]
    min_temps = [d['min_temperature'] for d in weather_data if d.get('min_temperature') is not None]
    precipitations = [d['precipitation'] for d in weather_data if d.get('precipitation') is not None]
    
    if not max_temps or not min_temps:
        avg_temp = 0
        temp_range = (0, 0)
    else:
        # Calculate average temperature from max and min
        avg_temp = (sum(max_temps) + sum(min_temps)) / (len(max_temps) + len(min_temps))
        temp_range = (min(min_temps), max(max_temps))
    
    if not precipitations:
        total_precipitation = 0
        rainy_days = 0
    else:
        total_precipitation = sum(precipitations)
        rainy_days = sum(1 for p in precipitations if p > 0)
    
    # Get unique weather descriptions using the correct key name
    descriptions = [d['weather_description'] for d in weather_data if d.get('weather_description')]
    unique_descriptions = list(set(descriptions))
    
    summary = f"""平均气温: {avg_temp:.1f}°C
温度范围: {temp_range[0]:.1f}°C - {temp_range[1]:.1f}°C
总降水量: {total_precipitation:.1f}mm
降水天数: {rainy_days}天
天气类型: {', '.join(unique_descriptions[:3])}"""
    
    return summary
