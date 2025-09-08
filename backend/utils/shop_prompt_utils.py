"""
Shop percentage forecasting prompt utilities.
Contains helper functions for building shop-level sales distribution forecasting prompts.
"""

import pandas as pd
import json
import logging
from pathlib import Path
from typing import Dict, List, Any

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

def create_historical_data_table(historical_data: pd.DataFrame) -> str:
    """
    Create a markdown table from historical percentage data.
    
    Args:
        historical_data (pd.DataFrame): Historical percentage data
        
    Returns:
        str: Markdown table string or message if no data
    """
    if historical_data.empty:
        return "No historical data available"
    
    # Define table columns
    columns = ['Month Start Date', 'Shop Code', 'Shop Name', 'Monthly Sales', 
               'Sales Percentage (%)', 'On Promotion', 'Holidays']
    
    # Prepare table data
    table_data = []
    for _, row in historical_data.iterrows():
        table_data.append([
            row['month_start'].strftime('%Y-%m-%d'),
            str(row['shop_code']),
            str(row['shop_name']),
            f"{row['sale_qty']:.1f}",
            f"{row['sales_percentage']:.2f}",
            'Yes' if row['if_promotion'] == 1 else 'No',
            str(row.get('month_holidays', 'None'))
        ])
    
    # Create markdown table
    header = f"| {' | '.join(columns)} |"
    separator = f"|{'---|' * len(columns)}"
    body = '\n'.join([f"| {' | '.join(row)} |" for row in table_data])
    
    return f"{header}\n{separator}\n{body}"

def build_product_info_section(forecast_task) -> str:
    """
    Build the product information section.
    
    Args:
        forecast_task: PercentageForecastTask object
        
    Returns:
        str: Formatted product information section
    """
    return f"""### Product Information
- Product Code: {forecast_task.goods_code}
- Product Name: {forecast_task.goods_name}
- Promotion Period: {forecast_task.promotion_period}
"""

def build_shop_info_section(historical_data: pd.DataFrame) -> str:
    """
    Build the shop information section from historical data.
    
    Args:
        historical_data (pd.DataFrame): Historical data containing shop information
        
    Returns:
        str: Formatted shop information section
    """
    shop_info = "### Shop Information\n"
    
    if historical_data.empty:
        shop_info += "No shop information available from historical data\n"
        return shop_info
    
    # Get unique shops from historical data
    historical_shops = historical_data[['shop_code', 'shop_name']].drop_duplicates()
    historical_shops = historical_shops.sort_values('shop_code')
    
    for i, (_, shop_row) in enumerate(historical_shops.iterrows(), 1):
        shop_info += f"{i}. {shop_row['shop_name']} (Code: {shop_row['shop_code']})\n"
    
    return shop_info

def create_json_response_template(historical_data: pd.DataFrame, forecast_task) -> Dict[str, Any]:
    """
    Create the JSON response template for the LLM.
    
    Args:
        historical_data (pd.DataFrame): Historical data for extracting shop information
        forecast_task: PercentageForecastTask object
        
    Returns:
        Dict[str, Any]: JSON template structure
    """
    # Create shop percentages template
    shop_percentages_template = []
    
    if not historical_data.empty:
        historical_shops = historical_data[['shop_code', 'shop_name']].drop_duplicates()
        historical_shops = historical_shops.sort_values('shop_code')
        
        # Take only first 2 shops as examples to keep template concise
        example_shops = historical_shops.head(2)
        for _, shop_row in example_shops.iterrows():
            shop_percentages_template.append({
                "shop_code": str(shop_row['shop_code']),
                "shop_name": str(shop_row['shop_name']),
                "predicted_percentage": 0.0
            })
        
        # Add placeholder for remaining shops if more than 2 exist
        if len(historical_shops) > 2:
            shop_percentages_template.append({
                "shop_code": "...",
                "shop_name": "Other shops...",
                "predicted_percentage": 0.0
            })
    else:
        # Fallback template when no historical data
        shop_percentages_template = [{
            "shop_code": "shop_code",
            "shop_name": "shop_name", 
            "predicted_percentage": 0.0
        }]
    
    return {
        "forecast_period": forecast_task.promotion_period,
        "product_code": forecast_task.goods_code,
        "product_name": forecast_task.goods_name,
        "shop_percentages": shop_percentages_template,
        "total_percentage_check": 100.0,
        "analysis_summary": "Analysis summary and forecast rationale"
    }

def get_forecast_period_info(promotion_period: str, holidays: Dict[str, Any], 
                           is_weekend_func) -> str:
    """
    Get weather and holiday information for the forecast period.
    
    Args:
        promotion_period (str): Promotion period string (e.g., "2024-07-01~2024-07-14")
        holidays (Dict[str, Any]): Holiday data
        is_weekend_func: Function to check if a date is weekend
        
    Returns:
        str: Formatted period information
    """
    period_info = "### Forecast Period Information\n"
    
    if '~' not in promotion_period and ' to ' not in promotion_period:
        period_info += "Invalid promotion period format, unable to retrieve detailed information.\n"
        return period_info
    
    try:
        # Handle both '~' and 'to' formats
        if '~' in promotion_period:
            start_str, end_str = promotion_period.split('~')
        elif ' to ' in promotion_period:
            start_str, end_str = promotion_period.split(' to ')
        else:
            raise ValueError("Invalid promotion period format")
        start_date = pd.to_datetime(start_str.strip())
        end_date = pd.to_datetime(end_str.strip())
        
        # Get holidays in period
        holidays_in_period = []
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            if date_str in holidays:
                for holiday in holidays[date_str]:
                    holidays_in_period.append(f"{date_str}: {holiday}")
            current_date += pd.Timedelta(days=1)
        
        if holidays_in_period:
            period_info += "**Holidays during promotion period:**\n"
            for holiday in holidays_in_period:
                period_info += f"- {holiday}\n"
        else:
            period_info += "No special holidays during the promotion period.\n"
        
        # Add weekend information
        weekends = []
        current_date = start_date
        while current_date <= end_date:
            if is_weekend_func(current_date):
                weekends.append(current_date.strftime('%Y-%m-%d'))
            current_date += pd.Timedelta(days=1)
        
        if weekends:
            period_info += f"**Weekends during promotion period:** {', '.join(weekends)}\n"
        
    except Exception as e:
        logger.warning(f"Error processing forecast period info: {e}")
        period_info += "Unable to parse promotion period information.\n"
    
    return period_info

def assemble_full_prompt(system_message: str, product_info: str, shop_info: str,
                        historical_table: str, period_info: str, requirements: str,
                        json_template: str) -> str:
    """
    Assemble all components into the final prompt.
    
    Args:
        system_message (str): System message template
        product_info (str): Product information section
        shop_info (str): Shop information section
        historical_table (str): Historical data table
        period_info (str): Forecast period information
        requirements (str): Requirements template
        json_template (str): JSON template as string
        
    Returns:
        str: Complete assembled prompt
    """
    return f"""
{system_message}

{product_info}

{shop_info}

### Historical Sales Distribution Data (Monthly)
{historical_table}

{period_info}

{requirements}

```json
{json_template}
```
"""