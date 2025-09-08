"""
Prompt utilities for the forecasting system.
Contains helper functions for building prompts and processing data.
"""

import pandas as pd
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional
from datetime import datetime, timedelta

from services.weather_service import WeatherService, format_weather_summary
from utils.weekend_util import get_weekend_label

logger = logging.getLogger(__name__)

def load_template(template_name: str) -> str:
    """
    Load a prompt template from the templates directory.
    
    Args:
        template_name (str): Name of the template file (without .txt extension)
        
    Returns:
        str: Template content
    """
    template_path = Path(__file__).parents[1] / 'templates' / f'{template_name}.txt'
    
    try:
        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    except FileNotFoundError:
        logger.error(f"Template file not found: {template_path}")
        raise
    except Exception as e:
        logger.error(f"Error loading template {template_name}: {str(e)}")
        raise

def calculate_forecasting_horizon(promotion_period: str) -> str:
    """
    Calculate the forecasting horizon description based on the promotion period.
    
    Args:
        promotion_period (str): Promotion period in format "YYYY-MM-DD ~ YYYY-MM-DD" or "YYYY-MM-DD to YYYY-MM-DD"
        
    Returns:
        str: Human-readable description of the forecasting horizon
    """
    logger.info(f"Calculating forecasting horizon for period: {promotion_period}")  
    if not promotion_period or ('~' not in promotion_period and 'to' not in promotion_period):
        return "the specified period"
    
    try:
        # Handle both "to" and "~" delimiters
        if 'to' in promotion_period:
            start_str, end_str = [date.strip() for date in promotion_period.split('to')]
        else:
            start_str, end_str = [date.strip() for date in promotion_period.split('~')]
        
        start_date = pd.to_datetime(start_str)
        end_date = pd.to_datetime(end_str)
        
        # Calculate the number of days
        days_diff = (end_date - start_date).days + 1  # +1 to include both start and end dates
        
        # Only use special formats for exact matches
        if days_diff == 1:
            return "the next day"
        elif days_diff == 7:
            return "the next week"
        elif days_diff == 14:
            return "the next two weeks"
        elif days_diff == 21:
            return "the next three weeks"
        elif days_diff == 28:
            return "the next four weeks"
        else:
            # For all other cases, use "the next X days" format
            return f"the next {days_diff} days"
            
    except Exception as e:
        logger.warning(f"Could not parse promotion period '{promotion_period}': {str(e)}")
        return "the specified forecasting period"

def load_and_customize_system_message(promotion_period: str) -> str:
    """
    Load the system message template and customize it based on the forecasting horizon.
    
    Args:
        promotion_period (str): Promotion period in format "YYYY-MM-DD ~ YYYY-MM-DD"
        
    Returns:
        str: Customized system message with dynamic forecasting horizon
    """
    # Load the base template
    template = load_template('system_message')
    
    # Calculate the forecasting horizon
    horizon = calculate_forecasting_horizon(promotion_period)
    
    # Replace possible hardcoded text with the dynamic horizon
    # Handle both "the next two weeks" and "the specified period"
    customized_template = template.replace("the next two weeks", horizon)
    customized_template = customized_template.replace("the specified period", horizon)
    
    return customized_template

def process_historical_data(
    historical_data_df: pd.DataFrame, 
    prediction_task: dict,
    holidays: Dict[str, Any]
) -> Tuple[pd.DataFrame, str]:
    """
    Process historical data and create aggregated DataFrame with summary statistics.
    
    Args:
        historical_data_df (pd.DataFrame): Raw historical data
        prediction_task (dict): Prediction task parameters
        holidays (Dict[str, Any]): Holiday data
        
    Returns:
        Tuple[pd.DataFrame, str]: Processed DataFrame and summary statistics string
    """
    if historical_data_df.empty:
        product_name = prediction_task.get('goods_name', 'Unknown Product')
        raise ValueError(f"No historical data found for product '{product_name}'. Cannot generate forecast without historical sales data.")
    
    # Create working copy
    df_working = historical_data_df.copy()
    
    # Convert date to proper datetime for grouping
    df_working['date_parsed'] = df_working['Date'].apply(lambda x: 
        pd.to_datetime(str(int(float(x))), format='%Y%m%d') if pd.notna(x) else pd.NaT
    )
    
    # Filter historical data to avoid data leakage
    forecast_start_date = _parse_forecast_start_date(prediction_task)
    if forecast_start_date is not None:
        df_working = df_working[df_working['date_parsed'] < forecast_start_date]
        logger.info(f"Filtered historical data to before {forecast_start_date.strftime('%Y-%m-%d')}")
    
    # Aggregate data by date
    daily_summary = _aggregate_daily_data(df_working)
    
    # Apply history window limits
    history_days = prediction_task.get('history_days', 365)
    max_rows = min(history_days, len(daily_summary))
    
    if len(daily_summary) > max_rows:
        daily_summary = daily_summary.tail(max_rows)
        logger.info(f"Limited historical data to most recent {max_rows} days")
    
    # Format data for display
    df_for_table = _format_display_data(daily_summary, holidays)
    
    # Generate summary statistics
    summary_stats = _generate_summary_statistics(
        df_for_table, historical_data_df, forecast_start_date
    )
    
    return df_for_table, summary_stats

def _parse_forecast_start_date(prediction_task: dict) -> Optional[pd.Timestamp]:
    """Parse forecast start date from prediction task."""
    forecast_start_date = None
    
    if 'start_date' in prediction_task:
        try:
            forecast_start_date = pd.to_datetime(prediction_task['start_date'])
        except:
            pass
    
    if forecast_start_date is None:
        try:
            period = prediction_task.get('promotion_period', '')
            if 'to' in period:
                start_str = period.split('to')[0].strip()
                forecast_start_date = pd.to_datetime(start_str)
            elif '~' in period:
                start_str = period.split('~')[0].strip()
                forecast_start_date = pd.to_datetime(start_str)
        except:
            logger.warning("Could not parse forecast start date, using all historical data")
    
    return forecast_start_date

def _aggregate_daily_data(df_working: pd.DataFrame) -> pd.DataFrame:
    """Aggregate data by date."""
    agg_dict = {
        'Sales': 'sum',          # Total sales per day
        'Price': 'mean',         # Average price per day
        'Discount': 'mean',      # Average discount per day
        'On Promotion': 'max'    # Any promotion on that day
    }
    
    daily_summary = df_working.groupby('date_parsed').agg(agg_dict).reset_index()
    return daily_summary.sort_values('date_parsed')

def _format_display_data(daily_summary: pd.DataFrame, holidays: Dict[str, Any]) -> pd.DataFrame:
    """Format aggregated data for display in prompt."""
    df_for_table = pd.DataFrame()
    
    # Format the aggregated data
    df_for_table['Date'] = daily_summary['date_parsed'].dt.strftime('%Y-%m-%d')
    df_for_table['Sales'] = daily_summary['Sales'].round(0).astype(int)
    df_for_table['Price'] = daily_summary['Price'].round(2)
    
    # Format discount
    df_for_table['Discount'] = daily_summary['Discount'].apply(
        lambda x: f"{(1 - x) * 100:.0f}%" if pd.notna(x) and x < 1.0 else "No Discount"
    )
    
    # Format promotion status
    df_for_table['On Promotion'] = daily_summary['On Promotion'].apply(lambda x: 'Yes' if x > 0 else 'No')
    
    # Add holiday and weekend information
    holiday_info = []
    weekend_info = []
    
    for _, row in df_for_table.iterrows():
        try:
            date_str = row['Date']
            date_obj = pd.to_datetime(date_str)
            
            # Check holidays
            if date_str in holidays:
                holiday_names = list(holidays[date_str])
                holiday_info.append(', '.join(holiday_names))
            else:
                holiday_info.append('')
            
            # Check weekends
            weekend_info.append(get_weekend_label(date_obj))
            
        except Exception as e:
            logger.warning("Error processing date for holiday/weekend: %s", str(e))
            holiday_info.append('')
            weekend_info.append('')
    
    df_for_table['Holiday'] = holiday_info
    df_for_table['Weekend'] = weekend_info
    
    return df_for_table

def _generate_summary_statistics(
    df_for_table: pd.DataFrame, 
    original_df: pd.DataFrame,
    forecast_start_date: Optional[pd.Timestamp]
) -> str:
    """Generate summary statistics string."""
    total_days = len(df_for_table)
    total_sales = df_for_table['Sales'].sum()
    avg_daily_sales = df_for_table['Sales'].mean()
    promo_days = (df_for_table['On Promotion'] == 'Yes').sum()
    
    # Date range info
    if total_days > 0:
        first_date = df_for_table['Date'].iloc[0]
        last_date = df_for_table['Date'].iloc[-1]
        date_range_info = f"from {first_date} to {last_date}"
    else:
        date_range_info = "No data"
    
    forecast_info = ""
    if forecast_start_date is not None:
        forecast_info = f"- Forecast start date: {forecast_start_date.strftime('%Y-%m-%d')} (historical data strictly before this date)\n"
    
    return f"""
**Data Summary**:
- Analysis days: {total_days} days ({date_range_info})
- Total sales: {total_sales:,} units
- Average daily sales: {avg_daily_sales:.1f} units
- Promotion days: {promo_days} days ({promo_days/total_days*100:.1f}%)
{forecast_info}- Data source: Aggregated {len(original_df):,} original records by date

**Note**: The data in the table is aggregated by date. Sales are the total for all stores on that day, price and discount are daily averages. Historical data strictly excludes forecast period and later dates to ensure prediction authenticity.
"""

def build_forecast_task_info(prediction_task: dict, holidays: Dict[str, Any]) -> str:
    """
    Build the forecast task information section of the prompt.
    
    Args:
        prediction_task (dict): Prediction task parameters
        holidays (Dict[str, Any]): Holiday data
        
    Returns:
        str: Formatted task information string
    """
    promotion_period = prediction_task.get('promotion_period', 'Not specified')
    
    # Parse promotion period and check for holidays
    period_holidays = []
    start_date = None
    end_date = None
    
    if promotion_period and ('~' in promotion_period or ' to ' in promotion_period):
        try:
            # Handle both "~" and "to" delimiters
            if '~' in promotion_period:
                date_parts = promotion_period.split('~')
            elif ' to ' in promotion_period:
                date_parts = promotion_period.split(' to ')
            else:
                date_parts = []
            
            if len(date_parts) == 2:
                start_date = date_parts[0].strip()
                end_date = date_parts[1].strip()
                period_holidays = _get_holidays_for_period(start_date, end_date, holidays)
        except Exception as e:
            logger.warning("Error parsing promotion period: %s", str(e))
    
    # Build task info
    task_info_parts = [
        "### Forecast Task",
        f"Promotion period: {promotion_period}",
    ]
    
    # Add holiday information
    if period_holidays:
        holiday_summary = [f"{holiday['date']} - {holiday['name']}" for holiday in period_holidays]
        task_info_parts.append("**Note: The promotion period includes the following holidays:**")
        task_info_parts.extend([f"  - {h}" for h in holiday_summary])
        task_info_parts.append("")
    
    # Add weather information
    if start_date and end_date:
        city = prediction_task.get('city', 'Beijing')  # Use city from prediction task
        weather_info = _get_weather_info(start_date, end_date, city)
        if weather_info:
            task_info_parts.extend(weather_info)
        else:
            # Provide fallback weather information if weather service fails
            task_info_parts.extend([
                "**Weather forecast during promotion period:**",
                f"  Weather data for {city} is not available, but consider typical seasonal patterns for July in China:",
                "  - Summer season with high temperatures (25-35°C)",
                "  - Possible rain and humidity affecting customer shopping patterns",
                "  - Hot weather may increase demand for cleaning products",
                ""
            ])
    
    # Add product information
    task_info_parts.extend(_build_product_info(prediction_task))
    
    return "\n".join(task_info_parts)

def _get_holidays_for_period(start_date: str, end_date: str, holidays: Dict[str, Any]) -> List[Dict[str, str]]:
    """Get holidays for a specific period."""
    try:
        start = pd.to_datetime(start_date)
        end = pd.to_datetime(end_date)
        
        period_holidays = []
        current = start
        
        while current <= end:
            date_str = current.strftime('%Y-%m-%d')
            if date_str in holidays:
                for holiday_name in holidays[date_str]:
                    period_holidays.append({
                        'date': date_str,
                        'name': holiday_name
                    })
            current += pd.Timedelta(days=1)
            
        return period_holidays
        
    except Exception as e:
        logger.error("Error getting holidays for period: %s", str(e))
        return []

def _get_weather_info(start_date: str, end_date: str, city: str = None) -> List[str]:
    """Get weather information for the forecast period."""
    weather_service = WeatherService()
    if not city:
        city = 'Beijing'  # Default to Beijing if no city provided
    
    weather_info = []
    
    if city:
        logger.info("Fetching weather data for %s from %s to %s", city, start_date, end_date)
        weather_data = weather_service.get_weather_forecast(city, start_date, end_date)
        
        if weather_data:
            weather_summary = format_weather_summary(weather_data)
            weather_info.append("**Weather forecast during promotion period:**")
            weather_info.append(f"  {weather_summary}")
            
            # Add detailed daily weather for short periods
            if len(weather_data) <= 7:
                weather_info.append("  Detailed weather:")
                for day_weather in weather_data:
                    weather_info.append(
                        f"    - {day_weather['date']}: {day_weather['weather_description']}, "
                        f"temperature {day_weather['min_temperature']:.0f}°C ~ {day_weather['max_temperature']:.0f}°C, "
                        f"precipitation {day_weather['precipitation']:.1f}mm"
                    )
            weather_info.append("")
        else:
            logger.warning("No weather data available for %s", city)
    
    return weather_info

def _build_product_info(prediction_task: dict) -> List[str]:
    """Build product information section."""
    goods_code = prediction_task.get('goods_code', 'Unknown Product Code')
    
    # Get pricing information
    original_price = prediction_task.get('original_price')
    sale_price = prediction_task.get('sale_price')
    discount_rate = prediction_task.get('discount_rate')
    
    # Format pricing info
    original_price_str = f"¥{original_price:.2f}" if original_price else "N/A"
    sale_price_str = f"¥{sale_price:.2f}" if sale_price else "N/A"
    discount_rate_str = f"{discount_rate:.1f}%" if discount_rate else "N/A"
    
    # Legacy discount handling for backwards compatibility
    discount_value = prediction_task.get('discount', 0.0)
    if isinstance(discount_value, (int, float)) and not discount_rate:
        discount_rate_str = f"{(1 - discount_value) * 100:.0f}%"
    
    # Legacy price handling for backwards compatibility
    legacy_price = prediction_task.get('price')
    if legacy_price and not original_price:
        original_price_str = str(legacy_price)
    
    return [
        "Product information:",
        f"  `category`: {prediction_task.get('category', 'N/A')}",
        f"  `goods_code`: {goods_code}",
        f"  `goods_name`: {prediction_task.get('goods_name', 'Unknown Product')}",
        f"  `original_price`: {original_price_str}",
        f"  `sale_price`: {sale_price_str}",
        f"  `discount_rate`: {discount_rate_str}",
    ]

def create_markdown_table(df_for_table: pd.DataFrame) -> str:
    """
    Create a markdown table from the processed DataFrame.
    
    Args:
        df_for_table (pd.DataFrame): Processed data for display
        
    Returns:
        str: Markdown table string
    """
    header = f"| {' | '.join(df_for_table.columns)} |"
    separator = f"|{'---|' * len(df_for_table.columns)}"
    body = '\n'.join([f"| {' | '.join(map(str, row))} |" for _, row in df_for_table.iterrows()])
    
    return f"{header}\n{separator}\n{body}"