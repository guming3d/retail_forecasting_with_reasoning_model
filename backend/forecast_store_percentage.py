#!/usr/bin/env python3
"""
Shop Sales Percentage Forecasting System

This module provides functionality to forecast the percentage of sales quantity
for each shop for specific products. It analyzes historical data, aggregates
daily sales to monthly totals, and generates forecasts using LLM-based predictions.

Key Features:
- Extract unique shop information for specific products
- Filter and aggregate sales data from daily to monthly
- Generate system prompts for percentage-based forecasting
- Reuse existing forecasting infrastructure
- Maintain compatibility with the main forecasting system

"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Set, Any, Union
import json
import argparse
from dataclasses import dataclass
from collections import defaultdict

# Import utilities from existing modules
from forecasting_system import (
    log_prompt_response, 
    load_holiday_data, 
    call_llm_api,
    parse_llm_response
)
from utils.weekend_util import get_weekend_label, is_weekend
from services.weather_service import WeatherService, format_weather_summary

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ShopInfo:
    """Data class to store shop information."""
    shop_code: str
    shop_name: str
    city: str

@dataclass
class PercentageForecastTask:
    """Data class for percentage forecasting task parameters."""
    goods_code: str
    goods_name: str
    promotion_period: str
    shops: List[ShopInfo]
    base_discount: float = 1.0
    base_price: float = 0.0

class ShopPercentageForecaster:
    """
    Main class for forecasting shop-level sales percentages for specific products.
    """
    
    def __init__(self, data_path: str):
        """
        Initialize the shop percentage forecaster.
        
        Args:
            data_path (str): Path to the main CSV data file
        """
        from utils.forecast_util import resolve_data_file_path
        self.data_path = resolve_data_file_path(data_path)
        self.data_df = None
        self.holidays = load_holiday_data()
        
        # Validate data file exists
        if not self.data_path.exists():
            raise FileNotFoundError(f"Data file not found: {data_path}")
    
    def load_data(self) -> pd.DataFrame:
        """
        Load and preprocess the main data file.
        
        Returns:
            pd.DataFrame: The loaded and preprocessed data
        """
        try:
            logger.info(f"Loading data from {self.data_path}")
            self.data_df = pd.read_csv(self.data_path, encoding='utf-8')
            
            # Convert date column to datetime
            self.data_df['dt'] = pd.to_datetime(self.data_df['dt'], format='%Y%m%d')
            
            # Ensure numeric columns
            numeric_cols = ['sale_qty', 'if_promotion', 'sale_price', 'discount']
            for col in numeric_cols:
                if col in self.data_df.columns:
                    self.data_df[col] = pd.to_numeric(self.data_df[col], errors='coerce')
            
            logger.info(f"Successfully loaded {len(self.data_df)} records")
            return self.data_df
            
        except Exception as e:
            logger.error(f"Error loading data: {e}")
            raise
    
    def get_unique_shops_for_product(self, goods_identifier: str, identifier_type: str = 'code') -> List[ShopInfo]:
        """
        Get unique shop information for a specific product.
        
        Args:
            goods_identifier (str): Product code or name
            identifier_type (str): 'code' for goods_code, 'name' for goods_name
            
        Returns:
            List[ShopInfo]: List of unique shops that sell this product
        """
        if self.data_df is None:
            self.load_data()
        
        # Ensure data is loaded
        if self.data_df is None:
            raise RuntimeError("Failed to load data")
        
        # Filter data for the specific product
        if identifier_type == 'code':
            # Convert identifier to numeric if needed
            try:
                goods_code_num = int(goods_identifier)
                product_data = self.data_df[self.data_df['goods_code'] == goods_code_num]
            except (ValueError, TypeError):
                product_data = self.data_df[self.data_df['goods_code'] == goods_identifier]
        else:
            product_data = self.data_df[self.data_df['goods_name'] == goods_identifier]
        
        if product_data.empty:
            logger.warning(f"No data found for product {identifier_type}: {goods_identifier}")
            return []
        
        # Get unique shop information
        unique_shops = product_data[['shop_code', 'shop_name', 'city']].drop_duplicates()
        
        shops = []
        for _, row in unique_shops.iterrows():
            shops.append(ShopInfo(
                shop_code=str(row['shop_code']),
                shop_name=str(row['shop_name']),
                city=str(row['city'])
            ))
        
        logger.info(f"Found {len(shops)} unique shops for product {goods_identifier}")
        return shops
    
    def filter_product_data(self, goods_identifier: str, identifier_type: str = 'code') -> pd.DataFrame:
        """
        Filter data for a specific product.
        
        Args:
            goods_identifier (str): Product code or name
            identifier_type (str): 'code' for goods_code, 'name' for goods_name
            
        Returns:
            pd.DataFrame: Filtered product data
        """
        if self.data_df is None:
            self.load_data()
        
        # Ensure data is loaded
        if self.data_df is None:
            raise RuntimeError("Failed to load data")
        
        if identifier_type == 'code':
            # Convert identifier to numeric if needed
            try:
                goods_code_num = int(goods_identifier)
                filtered_data = self.data_df[self.data_df['goods_code'] == goods_code_num].copy()
            except (ValueError, TypeError):
                filtered_data = self.data_df[self.data_df['goods_code'] == goods_identifier].copy()
        else:
            filtered_data = self.data_df[self.data_df['goods_name'] == goods_identifier].copy()
        
        if filtered_data.empty:
            logger.warning(f"No data found for product {identifier_type}: {goods_identifier}")
        
        return filtered_data
    
    def aggregate_daily_to_monthly(self, daily_data: pd.DataFrame) -> pd.DataFrame:
        """
        Aggregate daily sales data to monthly data by shop.
        
        Args:
            daily_data (pd.DataFrame): Daily sales data
            
        Returns:
            pd.DataFrame: Monthly aggregated data
        """
        if daily_data.empty:
            return pd.DataFrame()
        
        # Create month identifier (first day of month)
        daily_data = daily_data.copy()
        daily_data['month_start'] = daily_data['dt'].dt.to_period('M').dt.start_time
        
        # Group by shop and month, aggregate sales
        agg_dict = {
            'sale_qty': 'sum',
            'if_promotion': 'max',  # If any day in month has promotion, consider month promotional
            'sale_price': 'mean',
            'goods_code': 'first',
            'goods_name': 'first'
        }
        
        # Add optional columns if they exist
        if 'discount' in daily_data.columns:
            agg_dict['discount'] = 'mean'
        if 'category' in daily_data.columns:
            agg_dict['category'] = 'first'
            
        monthly_agg = daily_data.groupby(['shop_code', 'shop_name', 'city', 'month_start']).agg(agg_dict).reset_index()
        
        # Add month ending date
        monthly_agg['month_end'] = monthly_agg['month_start'] + pd.offsets.MonthEnd(0)
        
        # Sort by month and shop
        monthly_agg = monthly_agg.sort_values(['month_start', 'shop_code'])
        
        logger.info(f"Aggregated to {len(monthly_agg)} monthly records from {len(daily_data)} daily records")
        return monthly_agg

    def aggregate_daily_to_weekly(self, daily_data: pd.DataFrame) -> pd.DataFrame:
        """
        Aggregate daily sales data to weekly data by shop.
        
        Args:
            daily_data (pd.DataFrame): Daily sales data
            
        Returns:
            pd.DataFrame: Weekly aggregated data
        """
        if daily_data.empty:
            return pd.DataFrame()
        
        # Create week identifier (Monday as start of week)
        daily_data = daily_data.copy()
        daily_data['week_start'] = daily_data['dt'] - pd.to_timedelta(daily_data['dt'].dt.dayofweek, unit='D')
        
        # Group by shop and week, aggregate sales
        agg_dict = {
            'sale_qty': 'sum',
            'if_promotion': 'max',  # If any day in week has promotion, consider week promotional
            'sale_price': 'mean',
            'goods_code': 'first',
            'goods_name': 'first'
        }
        
        # Add optional columns if they exist
        if 'discount' in daily_data.columns:
            agg_dict['discount'] = 'mean'
        if 'category' in daily_data.columns:
            agg_dict['category'] = 'first'
            
        weekly_agg = daily_data.groupby(['shop_code', 'shop_name', 'city', 'week_start']).agg(agg_dict).reset_index()
        
        # Add week ending date
        weekly_agg['week_end'] = weekly_agg['week_start'] + pd.Timedelta(days=6)
        
        # Sort by week and shop
        weekly_agg = weekly_agg.sort_values(['week_start', 'shop_code'])
        
        logger.info(f"Aggregated to {len(weekly_agg)} weekly records from {len(daily_data)} daily records")
        return weekly_agg
    
    def calculate_weekly_percentages(self, weekly_data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate percentage distribution of sales across shops for each week.
        
        Args:
            weekly_data (pd.DataFrame): Weekly aggregated data
            
        Returns:
            pd.DataFrame: Weekly data with percentage columns
        """
        if weekly_data.empty:
            return pd.DataFrame()
        
        weekly_data = weekly_data.copy()
        
        # Calculate total sales per week across all shops
        weekly_totals = weekly_data.groupby('week_start')['sale_qty'].sum().reset_index()
        weekly_totals.columns = ['week_start', 'total_weekly_sales']
        
        # Merge with original data
        weekly_with_totals = weekly_data.merge(weekly_totals, on='week_start', how='left')
        
        # Calculate percentage for each shop
        weekly_with_totals['sales_percentage'] = np.where(
            weekly_with_totals['total_weekly_sales'] > 0,
            (weekly_with_totals['sale_qty'] / weekly_with_totals['total_weekly_sales']) * 100,
            0
        )
        
        # Round percentage to 2 decimal places
        weekly_with_totals['sales_percentage'] = weekly_with_totals['sales_percentage'].round(2)
        
        return weekly_with_totals

    def calculate_monthly_percentages(self, monthly_data: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate percentage distribution of sales across shops for each month.
        
        Args:
            monthly_data (pd.DataFrame): Monthly aggregated data
            
        Returns:
            pd.DataFrame: Monthly data with percentage columns
        """
        if monthly_data.empty:
            return pd.DataFrame()
        
        monthly_data = monthly_data.copy()
        
        # Calculate total sales per month across all shops
        monthly_totals = monthly_data.groupby('month_start')['sale_qty'].sum().reset_index()
        monthly_totals.columns = ['month_start', 'total_monthly_sales']
        
        # Merge with original data
        monthly_with_totals = monthly_data.merge(monthly_totals, on='month_start', how='left')
        
        # Calculate percentage for each shop
        monthly_with_totals['sales_percentage'] = np.where(
            monthly_with_totals['total_monthly_sales'] > 0,
            (monthly_with_totals['sale_qty'] / monthly_with_totals['total_monthly_sales']) * 100,
            0
        )
        
        # Round percentage to 2 decimal places
        monthly_with_totals['sales_percentage'] = monthly_with_totals['sales_percentage'].round(2)
        
        return monthly_with_totals
    
    def prepare_historical_percentage_data(self, goods_identifier: str, 
                                         identifier_type: str = 'code',
                                         lookback_months: int = 3,
                                         reference_date: pd.Timestamp = None) -> pd.DataFrame:
        """
        Prepare historical percentage data for forecasting.
        
        Args:
            goods_identifier (str): Product code or name
            identifier_type (str): 'code' for goods_code, 'name' for goods_name
            lookback_months (int): Number of months to look back
            reference_date (pd.Timestamp): Reference date for lookback. If None, uses max date in data
            
        Returns:
            pd.DataFrame: Historical percentage data ready for forecasting
        """
        # Filter product data
        product_data = self.filter_product_data(goods_identifier, identifier_type)
        
        if product_data.empty:
            return pd.DataFrame()
        
        # Determine end date for historical data lookup
        if reference_date is not None:
            end_date = reference_date
        else:
            end_date = product_data['dt'].max()
        
        # Filter to last N months - use MonthBegin for cleaner month boundaries
        start_date = end_date - pd.offsets.MonthBegin(lookback_months)
        
        recent_data = product_data[product_data['dt'] >= start_date].copy()
        
        logger.info(f"Historical data lookup: {start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}, found {len(recent_data)} records")
        
        # Aggregate to monthly
        monthly_data = self.aggregate_daily_to_monthly(recent_data)
        
        # Calculate percentages
        percentage_data = self.calculate_monthly_percentages(monthly_data)
        
        # Add holiday and temporal information
        percentage_data = self._add_temporal_features(percentage_data)
        
        return percentage_data
    
    def _add_temporal_features(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Add temporal features like holidays and seasonal information.
        
        Args:
            data (pd.DataFrame): Input data with date columns
            
        Returns:
            pd.DataFrame: Data with added temporal features
        """
        if data.empty:
            return data
        
        data = data.copy()
        
        # Add holiday information for month
        holiday_info = []
        
        for _, row in data.iterrows():
            month_start = row['month_start']
            month_end = row['month_end']
            
            # Check for holidays in the month
            month_holidays = self._get_holidays_for_period(month_start, month_end)
            holiday_info.append(', '.join(month_holidays) if month_holidays else 'None')
        
        data['month_holidays'] = holiday_info
        
        return data
    
    def _get_holidays_for_period(self, start_date: pd.Timestamp, end_date: pd.Timestamp) -> List[str]:
        """
        Get holidays that fall within a date period.
        
        Args:
            start_date (pd.Timestamp): Period start date
            end_date (pd.Timestamp): Period end date
            
        Returns:
            List[str]: List of holiday names in the period
        """
        holidays_in_period = []
        
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            if date_str in self.holidays:
                holidays_in_period.extend(list(self.holidays[date_str]))
            current_date += pd.Timedelta(days=1)
        
        return list(set(holidays_in_period))  # Remove duplicates
    
    def construct_percentage_forecast_prompt(self, 
                                           historical_data: pd.DataFrame,
                                           forecast_task: PercentageForecastTask) -> str:
        """
        Construct system prompt for percentage-based forecasting.
        
        Args:
            historical_data (pd.DataFrame): Historical percentage data
            forecast_task (PercentageForecastTask): Forecasting task parameters
            
        Returns:
            str: Complete system prompt for LLM
        """
        from utils.shop_prompt_utils import (
            load_template,
            create_historical_data_table,
            build_product_info_section,
            build_shop_info_section,
            create_json_response_template,
            get_forecast_period_info,
            assemble_full_prompt
        )
        
        # Load system message template
        system_message = load_template('shop_percentage_system_message')
        
        # Create historical data table
        historical_table = create_historical_data_table(historical_data)
        
        # Build product information section
        product_info = build_product_info_section(forecast_task)
        
        # Build shop information section
        shop_info = build_shop_info_section(historical_data)
        
        # Get forecast period information
        period_info = get_forecast_period_info(
            forecast_task.promotion_period, 
            self.holidays, 
            is_weekend
        )
        
        # Load requirements template
        requirements = load_template('shop_percentage_requirements')
        
        # Create JSON response template
        json_template_dict = create_json_response_template(historical_data, forecast_task)
        json_template_str = json.dumps(json_template_dict, ensure_ascii=False, indent=2)
        
        # Assemble final prompt
        full_prompt = assemble_full_prompt(
            system_message=system_message,
            product_info=product_info,
            shop_info=shop_info,
            historical_table=historical_table,
            period_info=period_info,
            requirements=requirements,
            json_template=json_template_str
        )
        
        return full_prompt
    
    
    def validate_percentage_forecast(self, parsed_response: Dict, expected_shops: List[ShopInfo]) -> Dict:
        """
        Validate the percentage forecast results for data correctness.
        
        Args:
            parsed_response (Dict): LLM response containing shop percentages
            expected_shops (List[ShopInfo]): Expected shops that should be in the response
            
        Returns:
            Dict: Validation results with corrections if needed
        """
        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": [],
            "corrections_applied": False,
            "original_total": 0.0,
            "corrected_total": 100.0
        }
        
        # Check if response has shop_percentages
        if not isinstance(parsed_response, dict) or 'shop_percentages' not in parsed_response:
            validation_result["is_valid"] = False
            validation_result["errors"].append("Response missing 'shop_percentages' field")
            return validation_result
        
        shop_percentages = parsed_response['shop_percentages']
        if not isinstance(shop_percentages, list):
            validation_result["is_valid"] = False
            validation_result["errors"].append("'shop_percentages' must be a list")
            return validation_result
        
        # Extract expected shop codes
        expected_shop_codes = {str(shop.shop_code) for shop in expected_shops}
        expected_shop_count = len(expected_shop_codes)
        
        # Validate shop count
        actual_shop_count = len(shop_percentages)
        if actual_shop_count != expected_shop_count:
            validation_result["is_valid"] = False
            validation_result["errors"].append(
                f"Shop count mismatch: expected {expected_shop_count}, got {actual_shop_count}"
            )
        
        # Validate each shop entry and calculate total percentage
        total_percentage = 0.0
        response_shop_codes = set()
        valid_shops = []
        
        for i, shop_data in enumerate(shop_percentages):
            if not isinstance(shop_data, dict):
                validation_result["errors"].append(f"Shop entry {i} is not a dictionary")
                continue
            
            shop_code = str(shop_data.get('shop_code', ''))
            shop_name = str(shop_data.get('shop_name', ''))
            percentage = shop_data.get('predicted_percentage', 0.0)
            
            # Validate shop code exists in expected shops
            if shop_code not in expected_shop_codes:
                validation_result["warnings"].append(
                    f"Unexpected shop code: {shop_code} ({shop_name})"
                )
            
            # Validate percentage is numeric
            try:
                percentage = float(percentage)
                shop_data['predicted_percentage'] = percentage
            except (ValueError, TypeError):
                validation_result["errors"].append(
                    f"Invalid percentage for shop {shop_code}: {percentage}"
                )
                percentage = 0.0
                shop_data['predicted_percentage'] = 0.0
            
            total_percentage += percentage
            response_shop_codes.add(shop_code)
            valid_shops.append(shop_data)
        
        validation_result["original_total"] = total_percentage
        
        # Check for missing shops
        missing_shops = expected_shop_codes - response_shop_codes
        if missing_shops:
            validation_result["errors"].append(
                f"Missing shops in response: {', '.join(missing_shops)}"
            )
        
        # Validate total percentage is 100%
        percentage_tolerance = 0.01
        if abs(total_percentage - 100.0) > percentage_tolerance:
            validation_result["warnings"].append(
                f"Total percentage {total_percentage:.2f}% does not equal 100%"
            )
            
            # Auto-correct percentages to sum to 100%
            if total_percentage > 0 and len(valid_shops) > 0:
                correction_factor = 100.0 / total_percentage
                for shop_data in valid_shops:
                    original_pct = shop_data['predicted_percentage']
                    corrected_pct = original_pct * correction_factor
                    shop_data['predicted_percentage'] = round(corrected_pct, 2)
                
                validation_result["corrections_applied"] = True
                validation_result["warnings"].append(
                    f"Applied correction factor {correction_factor:.4f} to normalize percentages to 100%"
                )
                
                # Recalculate total after correction
                new_total = sum(shop['predicted_percentage'] for shop in valid_shops)
                validation_result["corrected_total"] = new_total
        
        # Update response with validated/corrected data
        parsed_response['shop_percentages'] = valid_shops
        
        # Add validation summary to response
        parsed_response['validation_summary'] = {
            "total_shops_expected": expected_shop_count,
            "total_shops_received": actual_shop_count,
            "original_percentage_total": validation_result["original_total"],
            "final_percentage_total": validation_result["corrected_total"],
            "corrections_applied": validation_result["corrections_applied"],
            "validation_passed": validation_result["is_valid"] and len(validation_result["errors"]) == 0
        }
        
        # Determine if validation passed (errors are critical, warnings are not)
        if validation_result["errors"]:
            validation_result["is_valid"] = False
        
        return validation_result
    
    def forecast_shop_percentages(self, 
                                 goods_identifier: str,
                                 promotion_period: str,
                                 identifier_type: str = 'code',
                                 lookback_months: int = 3,
                                 reference_date: pd.Timestamp = None) -> Dict:
        """
        Main method to forecast shop sales percentages.
        
        Args:
            goods_identifier (str): Product code or name
            promotion_period (str): Promotion period (e.g., "2024-07-01~2024-07-14")
            identifier_type (str): 'code' for goods_code, 'name' for goods_name
            lookback_months (int): Number of months of historical data to use
            reference_date (pd.Timestamp): Reference date for historical data lookup
            
        Returns:
            Dict: Forecast results with shop percentages
        """
        try:
            # Get unique shops for this product
            shops = self.get_unique_shops_for_product(goods_identifier, identifier_type)
            
            if not shops:
                logger.error(f"No shops found for product {goods_identifier}")
                return {"error": "No shops found for the specified product"}
            
            # Get product name for display
            product_data = self.filter_product_data(goods_identifier, identifier_type)
            if product_data.empty:
                logger.error(f"No data found for product {goods_identifier}")
                return {"error": "No data found for the specified product"}
            
            goods_name = product_data['goods_name'].iloc[0]
            goods_code = product_data['goods_code'].iloc[0]
            
            # Create forecast task
            forecast_task = PercentageForecastTask(
                goods_code=str(goods_code),
                goods_name=str(goods_name),
                promotion_period=promotion_period,
                shops=shops
            )
            
            # Prepare historical data
            historical_data = self.prepare_historical_percentage_data(
                goods_identifier, identifier_type, lookback_months, reference_date
            )
            
            if historical_data.empty:
                raise ValueError(f"No historical data available for product {goods_identifier}. Cannot generate forecast without historical data.")
            
            # Construct prompt
            prompt = self.construct_percentage_forecast_prompt(historical_data, forecast_task)
            
            # Log prompt
            log_prompt_response(
                prompt=prompt,
                response="",  # Will be filled after API call
                context={
                    "product_code": goods_code,
                    "product_name": goods_name,
                    "promotion_period": promotion_period,
                    "num_shops": len(shops),
                    "historical_months": len(historical_data['month_start'].unique()) if not historical_data.empty else 0
                }
            )
            
            # Call LLM API to get both parsed response and raw response
            product_details = {
                "goods_code": goods_code,
                "goods_name": goods_name,
                "promotion_period": promotion_period,
                "category": product_data['category'].iloc[0] if 'category' in product_data.columns else "Unknown"
            }
            
            # Import the raw API call function
            from core.llm_service.facade import call_llm_api_with_raw
            
            # Get both parsed and raw response
            llm_response = call_llm_api_with_raw(prompt, product_details)
            parsed_response = llm_response['forecast_data']
            raw_response = llm_response['raw_response']
            
            # Ensure we have a valid response
            if parsed_response is None:
                parsed_response = {"error": "Failed to parse LLM response"}
            
            # Validate and correct the forecast results
            if isinstance(parsed_response, dict) and 'error' not in parsed_response:
                validation_result = self.validate_percentage_forecast(parsed_response, shops)
                
                # Log validation results
                if validation_result["errors"]:
                    logger.error(f"Validation errors: {validation_result['errors']}")
                if validation_result["warnings"]:
                    logger.warning(f"Validation warnings: {validation_result['warnings']}")
                if validation_result["corrections_applied"]:
                    logger.info(f"Applied corrections to normalize percentages")
                
                # Add validation details to response
                parsed_response['validation_details'] = {
                    "errors": validation_result["errors"],
                    "warnings": validation_result["warnings"],
                    "corrections_applied": validation_result["corrections_applied"],
                    "validation_passed": validation_result["is_valid"]
                }
                
                # If validation failed with critical errors, mark as error
                if not validation_result["is_valid"]:
                    parsed_response['error'] = f"Validation failed: {'; '.join(validation_result['errors'])}"
            
            # Log response
            log_prompt_response(
                prompt="",  # Already logged above
                response=str(parsed_response),
                context={"response_type": "percentage_forecast"}
            )
            
            # Add raw prompt and response to the result
            if isinstance(parsed_response, dict):
                parsed_response['raw_prompt'] = prompt
                parsed_response['raw_response'] = raw_response
            
            return parsed_response
            
        except Exception as e:
            logger.error(f"Error in forecast_shop_percentages: {e}")
            return {"error": str(e)}
    
    def save_forecast_results(self, results: Dict, output_path: Optional[str] = None) -> str:
        """
        Save forecast results to JSON file.
        
        Args:
            results (Dict): Forecast results
            output_path (Optional[str]): Output file path
            
        Returns:
            str: Path to saved file
        """
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            product_name = results.get('product_name', 'unknown').replace(' ', '_')
            output_path = f"shop_percentage_forecast_{product_name}_{timestamp}.json"
        
        output_file_path = Path(output_path)
        output_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Forecast results saved to {output_file_path}")
        return str(output_file_path)

def main():
    """
    Main function for command-line usage.
    """
    import argparse
    
    parser = argparse.ArgumentParser(description='Shop Sales Percentage Forecasting')
    parser.add_argument('--data-path', required=True, help='Path to CSV data file')
    parser.add_argument('--goods-code', help='Product code to forecast')
    parser.add_argument('--goods-name', help='Product name to forecast')
    parser.add_argument('--promotion-period', required=True, 
                       help='Promotion period (e.g., 2024-07-01~2024-07-14)')
    parser.add_argument('--lookback-months', type=int, default=12,
                       help='Number of months of historical data to use')
    parser.add_argument('--output-path', help='Output file path for results')
    
    args = parser.parse_args()
    
    # Validate input
    if not args.goods_code and not args.goods_name:
        parser.error("Either --goods-code or --goods-name must be provided")
    
    # Initialize forecaster
    forecaster = ShopPercentageForecaster(args.data_path)
    
    # Determine product identifier
    if args.goods_code:
        identifier = args.goods_code
        identifier_type = 'code'
    else:
        identifier = args.goods_name
        identifier_type = 'name'
    
    # Run forecast
    logger.info(f"Starting percentage forecast for product {identifier}")
    results = forecaster.forecast_shop_percentages(
        goods_identifier=identifier,
        promotion_period=args.promotion_period,
        identifier_type=identifier_type,
        lookback_months=args.lookback_months
    )
    
    # Save results
    output_path = forecaster.save_forecast_results(results, args.output_path)
    
    # Print summary
    print(f"\n=== Forecast Summary ===")
    print(f"Product: {results.get('product_name', 'Unknown')}")
    print(f"Period: {results.get('forecast_period', 'Unknown')}")
    
    if 'shop_percentages' in results:
        print(f"\nShop Percentage Forecasts:")
        for shop in results['shop_percentages']:
            print(f"  {shop.get('shop_name', 'Unknown')}: {shop.get('predicted_percentage', 0):.2f}%")
        
        # Display validation summary
        validation_summary = results.get('validation_summary', {})
        print(f"\nValidation Summary:")
        print(f"  Expected Shops: {validation_summary.get('total_shops_expected', 0)}")
        print(f"  Received Shops: {validation_summary.get('total_shops_received', 0)}")
        print(f"  Original Total: {validation_summary.get('original_percentage_total', 0):.2f}%")
        print(f"  Final Total: {validation_summary.get('final_percentage_total', 0):.2f}%")
        print(f"  Corrections Applied: {'Yes' if validation_summary.get('corrections_applied', False) else 'No'}")
        print(f"  Validation Passed: {'Yes' if validation_summary.get('validation_passed', False) else 'No'}")
        
        # Display validation details if available
        validation_details = results.get('validation_details')
        if validation_details:
            if validation_details.get('errors'):
                print(f"\nValidation Errors:")
                for error in validation_details['errors']:
                    print(f"  - {error}")
            if validation_details.get('warnings'):
                print(f"\nValidation Warnings:")
                for warning in validation_details['warnings']:
                    print(f"  - {warning}")
    
    if 'error' in results:
        print(f"\nError: {results['error']}")
    
    print(f"\nResults saved to: {output_path}")

if __name__ == "__main__":
    main()
