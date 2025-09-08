import pandas as pd
import logging
from pathlib import Path
from datetime import datetime
import json
from typing import Dict, List, Set
from services.weather_service import WeatherService, format_weather_summary
from utils.weekend_util import get_weekend_label

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Set up dedicated logger for prompts and responses
prompt_logger = logging.getLogger('prompt_response_logger')
prompt_logger.setLevel(logging.INFO)

# Create logs directory if it doesn't exist
log_dir = Path(__file__).parent / 'logs'
log_dir.mkdir(exist_ok=True)

# Create file handler for prompt/response logging
prompt_log_file = log_dir / f'prompts_responses_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
prompt_handler = logging.FileHandler(prompt_log_file, encoding='utf-8')
prompt_handler.setLevel(logging.INFO)

# Create formatter for better readability
prompt_formatter = logging.Formatter('\n' + '='*80 + '\n%(asctime)s - %(levelname)s\n' + '='*80 + '\n%(message)s\n')
prompt_handler.setFormatter(prompt_formatter)
prompt_logger.addHandler(prompt_handler)

def log_prompt_response(prompt: str, response: str, context: dict = None):
    """
    Log prompt and response in a human-readable format.
    
    Args:
        prompt (str): The prompt sent to LLM
        response (str): The response from LLM
        context (dict): Optional context information
    """
    log_message = []
    
    if context:
        log_message.append("CONTEXT:")
        for key, value in context.items():
            log_message.append(f"  {key}: {value}")
        log_message.append("")
    
    log_message.append("PROMPT:")
    log_message.append("-" * 40)
    log_message.append(prompt)
    log_message.append("-" * 40)
    log_message.append("")
    log_message.append("RESPONSE:")
    log_message.append("-" * 40)
    log_message.append(response)
    log_message.append("-" * 40)
    
    prompt_logger.info('\n'.join(log_message))

def read_and_filter_data(csv_file_path: str, goods_code: str) -> pd.DataFrame:
    """
    Reads sales data from a CSV file, filters it based on goods code,
    and returns relevant columns.

    Args:
        csv_file_path (str): The path to the CSV file.
        goods_code (str): The goods code to filter by.

    Returns:
        pd.DataFrame: A DataFrame containing the filtered data.
                      Returns an empty DataFrame if the file is not found or
                      no data matches the criteria.
    """
    try:
        from utils.forecast_util import resolve_data_file_path
        resolved_path = resolve_data_file_path(csv_file_path)
        df = pd.read_csv(resolved_path)
    except FileNotFoundError:
        logger.error("The file %s was not found", csv_file_path)
        return pd.DataFrame()

    # Column mapping from CSV columns to display names
    column_mapping = {
        'dt': 'Date',
        'discount': 'Discount', 
        'sale_price': 'Price',
        'sale_qty': 'Sales',
        'if_promotion': 'On Promotion'
    }

    # Filter the DataFrame using the actual CSV column names
    # Convert goods_code to int for comparison since CSV stores it as int
    try:
        goods_code_int = int(goods_code)
    except ValueError:
        logger.error("Invalid goods_code format: %s", goods_code)
        return pd.DataFrame(columns=['Date', 'Discount', 'Price', 'Sales', 'On Promotion'])
    
    filtered_df = df[
        (df['goods_code'] == goods_code_int)
        # City and shop filtering removed for web UI - analyze all locations
    ]

    # Define CSV columns to select and their corresponding display names
    csv_columns = ['dt', 'discount', 'sale_price', 'sale_qty', 'if_promotion']
    display_columns = ['Date', 'Discount', 'Price', 'Sales', 'On Promotion']
    
    # Check if all required columns exist
    if not all(col in df.columns for col in csv_columns):
        missing_cols = [col for col in csv_columns if col not in df.columns]
        logger.error("CSV file %s does not contain required columns: %s", 
                    csv_file_path, missing_cols)
        return pd.DataFrame(columns=display_columns)
    
    if filtered_df.empty:
        logger.warning("No data found for goods_code '%s' ", 
                      goods_code)
        return pd.DataFrame(columns=display_columns)
    
    # Select and rename columns
    result_df = pd.DataFrame()
    for csv_col, display_col in zip(csv_columns, display_columns):
        if csv_col in filtered_df.columns:
            result_df[display_col] = filtered_df[csv_col]
        else:
            result_df[display_col] = "N/A"
    
    return result_df

def load_holiday_data() -> Dict[str, Set[str]]:
    """
    Load holiday data from JSON files in the input_data/holiday directory.
    
    Returns:
        Dict[str, Set[str]]: Dictionary mapping date strings to holiday names
    """
    holiday_dir = Path(__file__).parent / 'input_data' / 'holiday'
    holidays = {}
    
    if not holiday_dir.exists():
        logger.warning("Holiday directory not found: %s", holiday_dir)
        return holidays
    
    # Load all JSON files in the holiday directory
    for json_file in holiday_dir.glob('*.json'):
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Parse holiday data
            for day in data.get('days', []):
                date_str = day.get('date', '')
                holiday_name = day.get('name', '')
                
                if date_str and holiday_name:
                    if date_str not in holidays:
                        holidays[date_str] = set()
                    holidays[date_str].add(holiday_name)
                    
            logger.info("Loaded holiday data from %s: %d holidays", json_file.name, len(data.get('days', [])))
            
        except Exception as e:
            logger.error("Error loading holiday file %s: %s", json_file, str(e))
    
    return holidays

def get_holidays_for_period(start_date: str, end_date: str, holidays: Dict[str, Set[str]]) -> List[Dict[str, str]]:
    """
    Get all holidays within a given date range.
    
    Args:
        start_date (str): Start date in YYYY-MM-DD format
        end_date (str): End date in YYYY-MM-DD format
        holidays (Dict[str, Set[str]]): Holiday data
        
    Returns:
        List[Dict[str, str]]: List of holidays with date and name
    """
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


def construct_prompt(historical_data_df: pd.DataFrame, prediction_task: dict) -> str:
    """
    Constructs a prompt string for the LLM based on historical sales data and a prediction task.

    Args:
        historical_data_df (pd.DataFrame): DataFrame with historical sales data.
                                           Expected columns: ['Date', 'Discount', 'Price', 'Sales', 'On Promotion'].
        prediction_task (dict): Dictionary containing details for the prediction task.
                                Expected keys: 'category', 'goods_name', 'city', 'price',
                                               'discount', 'shop_name', 'promotion_period'.

    Returns:
        str: A formatted prompt string for the LLM.
    """
    from utils.prompt_utils import (
        load_template, 
        process_historical_data, 
        build_forecast_task_info,
        create_markdown_table,
        load_and_customize_system_message
    )
    
    # Load and customize system message template based on forecasting horizon
    promotion_period = prediction_task.get('promotion_period', '')
    system_message = load_and_customize_system_message(promotion_period)
    
    # Load holiday data
    holidays = load_holiday_data()
    
    # Process historical data and get summary statistics
    df_for_table, summary_stats = process_historical_data(
        historical_data_df, prediction_task, holidays
    )
    
    # Create markdown table
    markdown_table = create_markdown_table(df_for_table)
    
    # Build task information
    task_info = build_forecast_task_info(prediction_task, holidays)
    
    # Load JSON template
    json_template = load_template('json_template')
    
    # Get product information
    product_name = prediction_task.get('goods_name', 'Unknown Product')
    goods_code = prediction_task.get('goods_code', 'Unknown Product Code')
    
    # Build user message parts
    user_message_parts = [
        f"## Historical Promotion Data (Product Code: {goods_code}, Product Name: {product_name})",
        f"{summary_stats}\n{markdown_table}",
        task_info,
        "Output requirements: Please strictly follow the JSON template below and do not output any extra text.",
        json_template
    ]
    
    user_message = "\n\n".join(user_message_parts)
    full_prompt = f"{system_message}\n\n{user_message}"
    
    return full_prompt

# Refactored LLM API functionality - now using modular service
from core.llm_service.facade import call_llm_api as call_llm_api_refactored

def call_llm_api(prompt: str, product_details: dict) -> dict:
    """
    Calls the Azure OpenAI API with the given prompt and returns the response.
    
    This function has been refactored to use a modular, maintainable service architecture.
    The new implementation provides better error handling, retry logic, and code organization
    while maintaining the same interface for backward compatibility.

    Args:
        prompt (str): The prompt string for the LLM.
        product_details (dict): A dictionary containing product information.
                                Expected keys: 'category', 'goods_name', 'city', 'price',
                                               'discount', 'shop_name'.

    Returns:
        dict: A Python dictionary representing the LLM API response.
    """
    return call_llm_api_refactored(prompt, product_details)

def parse_llm_response(llm_response_string: str) -> dict | None:
    """
    Parses a JSON string from the LLM response into a Python dictionary.
    Handles both direct forecast format and Azure OpenAI response wrapper format.

    Args:
        llm_response_string (str): The JSON string to parse.

    Returns:
        dict | None: The parsed Python dictionary if successful,
                     or None if parsing fails due to JSONDecodeError.
    """
    try:
        # Parse the JSON string
        parsed_dict = json.loads(llm_response_string)
        
        # Check if this is already in the expected forecast format
        if all(key in parsed_dict for key in ['city', 'shop_name', 'goods_name', 'forecast']):
            logger.debug("Response is already in forecast format")
            return parsed_dict
        
        # If it's wrapped in Azure OpenAI response structure, extract the forecast
        if "output" in parsed_dict and isinstance(parsed_dict["output"], list):
            for output_item in parsed_dict["output"]:
                if output_item.get("type") == "message" and "content" in output_item:
                    for content_item in output_item.get("content", []):
                        if content_item.get("type") == "output_text" and "text" in content_item:
                            # Parse the text content as JSON
                            inner_content = content_item["text"]
                            try:
                                return json.loads(inner_content)
                            except json.JSONDecodeError as e:
                                logger.error("Error parsing inner content as JSON: %s", str(e))
                                # Return the raw text if it can't be parsed as JSON
                                return {"raw_forecast_text": inner_content}
        
        # If we couldn't find the specific structure, check if it's in alternate format
        if "forecast" in parsed_dict and isinstance(parsed_dict["forecast"], dict):
            logger.warning("Response appears to be in alternate format, returning as-is")
            return parsed_dict
            
        # Otherwise return the whole response
        logger.warning("Expected structure not found in response, returning full response")
        return parsed_dict
        
    except json.JSONDecodeError as e:
        logger.error("Error decoding JSON: %s", str(e))
        return None

if __name__ == "__main__":
    # 1. Set up inputs
    from utils.forecast_util import resolve_data_file_path
    #csv_file_path = "merged_by_product.csv" # Actual file needs to exist for this to run
    csv_file_path = str(resolve_data_file_path("wm_microsoft_poc_0610.csv")) # Actual file needs to exist for this to run
    product_to_forecast = {
        "category": "调料",
        "goods_code": "926410",  # Using an actual product from the CSV
        "goods_name": "白猫生姜洗洁精 1.5kg 新老包装随机",  # Using an actual product from the CSV
        "price": 19.99,
        "discount": 0.75
    }
    prediction_task_details = product_to_forecast.copy()
    prediction_task_details["promotion_period"] = "2025-07-01 ~ 2025-07-14"

    # Create timestamped output directory for individual forecast
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = Path("./forecast_results") / f"forecast_{timestamp}_{product_to_forecast['goods_name'][:20].replace(' ', '_')}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Starting forecast for: {product_to_forecast['goods_name']} ")
    print(f"Output directory: {output_dir}")

    # 2. Call read_and_filter_data
    print(f"\nStep 1: Reading and filtering data from {csv_file_path}...")
    # Try to get goods_code first, fall back to goods_name if needed
    if 'goods_code' in product_to_forecast:
        product_identifier = str(product_to_forecast['goods_code'])
    else:
        # For backward compatibility, try to find goods_code by goods_name
        # This is a temporary solution for CLI usage
        import pandas as pd
        try:
            temp_df = pd.read_csv(csv_file_path)
            matching_rows = temp_df[temp_df['goods_name'] == product_to_forecast['goods_name']]
            if not matching_rows.empty:
                product_identifier = str(matching_rows.iloc[0]['goods_code'])
            else:
                print(f"Error: Could not find goods_code for goods_name: {product_to_forecast['goods_name']}")
                historical_data = pd.DataFrame()
        except Exception as e:
            print(f"Error reading CSV to find goods_code: {e}")
            historical_data = pd.DataFrame()
    
    if 'product_identifier' in locals():
        historical_data = read_and_filter_data(
            csv_file_path,
            product_identifier
        )

    if historical_data is None or historical_data.empty:
        print(f"Error: No historical data found for the specified product, city, and store or file not found. Exiting.")
        import sys
        sys.exit(1)
    else:
        print(f"Data filtered successfully. Found {len(historical_data)} relevant records.")
        print("Sample of filtered data:")
        print(historical_data.head().to_string()) # Print a sample

        # 3. Call construct_prompt
        print("\nStep 2: Constructing prompt...")
        prompt_text = construct_prompt(historical_data, prediction_task_details)
        print("Prompt constructed (first 600 chars):")
        print(prompt_text[:600] + "...") # Print a snippet of the prompt

        # 4. Call call_llm_api
        print("\nStep 3: Calling LLM API ...")
        # Pass product_to_forecast for product_details as it contains all necessary fields
        llm_response_dict = call_llm_api(prompt_text, product_to_forecast)
        
        # Convert dict to JSON string as per requirement (though parse_llm_response takes a string)
        # This simulates that an actual API might return a string that needs parsing.
        llm_response_json_string = json.dumps(llm_response_dict, ensure_ascii=False)
        print("LLM API response (JSON string):")
        print(llm_response_json_string)


        # 5. Call parse_llm_response
        print("\nStep 4: Parsing LLM response...")
        parsed_result = parse_llm_response(llm_response_json_string)

        # 6. Output the result
        print("\nStep 5: Final Parsed Result:")
        if parsed_result:
            # Pretty print the final dictionary in a human-readable format
            if isinstance(parsed_result, dict):
                # Check if it's the forecast data structure we expect
                if "forecast" in parsed_result and isinstance(parsed_result["forecast"], list):
                    print("\nProduct Forecast:")
                    print(f"Product: {parsed_result.get('goods_name', 'Unknown product')}")
                    print(f"Category: {parsed_result.get('category', 'N/A')}")
                    print(f"Location: {parsed_result.get('city', 'N/A')} - {parsed_result.get('shop_name', 'N/A')}")
                    print(f"Price: {parsed_result.get('price', 'N/A')} (Discount: {parsed_result.get('discount', 'N/A')})")
                    print("\nDaily Sales Forecast:")
                    
                    # Calculate total sales
                    total_sales = sum(item.get('sales', 0) for item in parsed_result["forecast"])
                    
                    # Print table header
                    print(f"{'Date':<12} | {'Sales Units':<10}")
                    print(f"{'-'*12} | {'-'*10}")
                    
                    # Print each day's forecast
                    for day in parsed_result["forecast"]:
                        print(f"{day.get('date', 'Unknown'):<12} | {day.get('sales', 0):<10}")
                    
                    # Print total
                    print(f"{'-'*12} | {'-'*10}")
                    print(f"{'Total':<12} | {total_sales:<10}")
                    
                    # Save forecast results to output directory
                    forecast_file = output_dir / 'forecast_results.json'
                    with open(forecast_file, 'w', encoding='utf-8') as f:
                        json.dump(parsed_result, f, ensure_ascii=False, indent=2)
                    print(f"\nForecast results saved to: {forecast_file}")
                elif "forecast" in parsed_result and isinstance(parsed_result["forecast"], dict):
                    # Handle alternate response format
                    print("\nForecast Summary:")
                    forecast_info = parsed_result["forecast"]
                    if "productDetails" in forecast_info:
                        details = forecast_info["productDetails"]
                        print(f"Product: {details.get('goods_name', 'Unknown product')}")
                        print(f"Category: {details.get('category', 'N/A')}")
                        print(f"Location: {details.get('city', 'N/A')} - {details.get('shop_name', 'N/A')}")
                    if "summary" in forecast_info:
                        print(f"\nSummary: {forecast_info['summary']}")
                    if "predictedSalesUnits" in forecast_info:
                        print(f"Total Predicted Sales: {forecast_info['predictedSalesUnits']} units")
                else:
                    # Fallback to regular JSON printing if it's not our expected format
                    print(json.dumps(parsed_result, indent=2, ensure_ascii=False))
            else:
                print(parsed_result)
        else:
            print("Error: Failed to parse LLM response or LLM response was empty.")

    print("\nForecasting process finished.")
    print(f"All output saved to: {output_dir}")
