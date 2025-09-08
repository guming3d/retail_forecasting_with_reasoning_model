import pandas as pd
import json
from pathlib import Path
import logging
from datetime import datetime
import argparse
from typing import List, Dict, Any, Optional
import sys

# Import functions from other modules
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from forecasting_system import (
    construct_prompt, 
    call_llm_api, 
    parse_llm_response
)
from forecast_backtester import create_timestamped_output_dir

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_forecast_for_product(
    full_data: pd.DataFrame, 
    product_info: Dict[str, Any], 
    promotion_period: str,
) -> Optional[Dict[str, Any]]:
    """
    Runs a single forecast for a given product and promotion period.
    
    Args:
        full_data (pd.DataFrame): The complete historical sales data.
        product_info (Dict[str, Any]): Dictionary with product details for the forecast.
        promotion_period (str): The future promotion period (e.g., "YYYY-MM-DD ~ YYYY-MM-DD").
        
    Returns:
        Optional[Dict[str, Any]]: The parsed forecast from the LLM, or None on failure.
    """
    logger.info("Starting forecast for product: '%s'", product_info['goods_name'])
    
    # 1. Get all historical data for the product.
    product_history = full_data[
        (full_data['goods_name'] == product_info['goods_name'])
    ]

    if product_history.empty:
        logger.warning("No historical data found for product '%s'. Skipping forecast.", product_info['goods_name'])
        return None

    logger.info("Found %d historical records for product '%s'.", len(product_history), product_info['goods_name'])

    # 2. Create prediction task. This uses the future-facing product_info.
    prediction_task = {
        'category': product_info.get('category', 'unknown'),
        'goods_name': product_info['goods_name'],
        'city': product_info.get('city', 'N/A'),
        'shop_name': product_info.get('shop_name', 'N/A'),
        'price': product_info.get('price'),
        'discount': product_info.get('discount'),
        'promotion_period': promotion_period
    }

    # Validate that price and discount are present
    if prediction_task['price'] is None or prediction_task['discount'] is None:
        logger.error("Product info for '%s' is missing 'price' or 'discount'. Skipping.", product_info['goods_name'])
        return None

    # 3. Construct prompt using historical data and the future task.
    history_df = pd.DataFrame({
        'dt': product_history['dt'],
        'discount': product_history['discount'],
        'sale_price': product_history['sale_price'],
        'sale_qty': product_history['sale_qty'],
        'if_promotion': product_history['if_promotion']
    })

    logger.info("Constructing prompt for LLM...")
    prompt = construct_prompt(history_df, prediction_task)

    # 4. Call LLM API.
    logger.info("Calling LLM API...")
    llm_response_dict = call_llm_api(prompt, prediction_task)

    if not llm_response_dict:
        logger.error("LLM API call returned no response for '%s'.", product_info['goods_name'])
        return None

    # 5. Parse response.
    llm_response_json_string = json.dumps(llm_response_dict, ensure_ascii=False)
    logger.info("Parsing LLM response...")
    parsed_result = parse_llm_response(llm_response_json_string)

    if parsed_result:
        logger.info("Successfully received and parsed forecast for '%s'.", product_info['goods_name'])
    else:
        logger.error("Failed to parse LLM response for '%s'.", product_info['goods_name'])

    return parsed_result

def load_full_data(data_path: str) -> Optional[pd.DataFrame]:
    """Loads and pre-processes the full dataset."""
    try:
        from utils.forecast_util import resolve_data_file_path
        resolved_path = resolve_data_file_path(data_path)
        full_data = pd.read_csv(resolved_path)
        if 'dt' in full_data.columns:
            dt_series = (
                full_data['dt']
                .astype(str)
                .str.strip()
                .str.zfill(8)
            )
            parsed_dt = pd.to_datetime(dt_series, format='%Y%m%d', errors='coerce')
            na_mask = parsed_dt.isna()
            if na_mask.any():
                parsed_dt.loc[na_mask] = pd.to_datetime(dt_series[na_mask], errors='coerce')
            if parsed_dt.isna().all():
                raise ValueError("Invalid date format in 'dt' column")
            full_data['dt'] = parsed_dt
            logger.info("Dataset loaded successfully. Date range: %s to %s",
                        full_data['dt'].min().strftime('%Y-%m-%d'),
                        full_data['dt'].max().strftime('%Y-%m-%d'))
            return full_data
        else:
            raise ValueError("Date column 'dt' not found")
    except Exception as e:
        logger.error("Error loading dataset from %s: %s", data_path, e)
        return None

def main():
    """Main function to run the forecasting process."""
    parser = argparse.ArgumentParser(description='Run promotion sales forecasting.')
    parser.add_argument('--data', type=str, default='../merged_by_product.csv',
                        help='Path to the historical sales data CSV file.')
    parser.add_argument('--products-json', type=str, required=True,
                        help='Path to the JSON file containing products to forecast.')
    parser.add_argument('--promotion-period', type=str, required=True,
                        help='Promotion period for the forecast, e.g., "2025-07-01 ~ 2025-07-14".')
    parser.add_argument('--output', type=str, default='./forecast_runs',
                        help='Base output directory for forecast results.')
    args = parser.parse_args()

    # --- Load Data ---
    full_data = load_full_data(args.data)
    if full_data is None:
        sys.exit(1)

    # --- Load Products ---
    try:
        with open(args.products_json, 'r', encoding='utf-8') as f:
            products_to_forecast = json.load(f)
        logger.info("Loaded %d products to forecast from %s", len(products_to_forecast), args.products_json)
    except Exception as e:
        logger.error("Failed to load or parse products JSON file %s: %s", args.products_json, e)
        sys.exit(1)

    if not products_to_forecast:
        logger.warning("Product JSON file is empty. Nothing to forecast.")
        sys.exit(0)

    # --- Run Forecasts ---
    output_dir = create_timestamped_output_dir(base_dir=args.output)
    logger.info("Forecast results will be saved to: %s", output_dir)
    
    all_forecasts = []
    for product_info in products_to_forecast:
        forecast = run_forecast_for_product(
            full_data=full_data,
            product_info=product_info,
            promotion_period=args.promotion_period
        )
        if forecast:
            all_forecasts.append(forecast)
            # Save individual forecast file
            product_name_safe = "".join(c for c in product_info['goods_name'] if c.isalnum() or c in (' ', '_')).rstrip()[:50]
            forecast_file = output_dir / f"forecast_{product_name_safe.replace(' ', '_')}.json"
            with open(forecast_file, 'w', encoding='utf-8') as f:
                json.dump(forecast, f, ensure_ascii=False, indent=2)
            logger.info("Individual forecast for '%s' saved to %s", product_info['goods_name'], forecast_file)

    # --- Save Combined Results ---
    if all_forecasts:
        combined_forecast_file = output_dir / 'all_forecasts.json'
        with open(combined_forecast_file, 'w', encoding='utf-8') as f:
            json.dump(all_forecasts, f, ensure_ascii=False, indent=2)
        logger.info("All forecasts combined and saved to %s", combined_forecast_file)
    else:
        logger.warning("No successful forecasts were generated.")

    logger.info("Forecasting process finished.")

if __name__ == "__main__":
    main()
