import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import matplotlib.pyplot as plt
import seaborn as sns
import json
from pathlib import Path
import logging
from typing import List, Dict, Tuple, Any, Optional
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import time
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import ast
import argparse
import platform
# Optional import - not critical for basic functionality
try:
    from backtest_log_analyzer import BacktestLogAnalyzer
    HAS_LOG_ANALYZER = True
except ImportError:
    BacktestLogAnalyzer = None
    HAS_LOG_ANALYZER = False

# Import functions from forecasting_system
from forecasting_system import read_and_filter_data, construct_prompt, call_llm_api, parse_llm_response, log_prompt_response

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Set up dedicated logger for backtest prompts and responses
backtest_prompt_logger = logging.getLogger('backtest_prompt_response_logger')
backtest_prompt_logger.setLevel(logging.INFO)

# Create logs directory if it doesn't exist
log_dir = Path(__file__).parent / 'logs'
log_dir.mkdir(exist_ok=True)

def create_timestamped_output_dir(base_dir: str = "./backtest_results") -> Path:
    """
    Create a timestamped output directory for backtest results.
    
    Args:
        base_dir (str): Base directory path for backtest results
        
    Returns:
        Path: The created directory path
    """
    # Create timestamp string
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create human-readable directory name
    dir_name = f"backtest_{timestamp}_forecast_analysis"
    
    # Create full path
    output_path = Path(base_dir) / dir_name
    
    # Create directory (including parent directories if needed)
    output_path.mkdir(parents=True, exist_ok=True)
    
    logger.info("Created output directory: %s", output_path)
    
    return output_path

# Create file handler for backtest prompt/response logging
backtest_log_file = log_dir / f'backtest_prompts_responses_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
backtest_handler = logging.FileHandler(backtest_log_file, encoding='utf-8')
backtest_handler.setLevel(logging.INFO)

# Create formatter
backtest_formatter = logging.Formatter('\n' + '='*80 + '\n%(asctime)s - BACKTEST - %(levelname)s\n' + '='*80 + '\n%(message)s\n')
backtest_handler.setFormatter(backtest_formatter)
backtest_prompt_logger.addHandler(backtest_handler)

class ForecastBackTester:
    """
    A class to perform back testing of forecasting models on historical promotion data.
    """
    
    def __init__(self, data_path: str, lookback_period: int = 365, test_window_days: int = 14, 
                 max_workers: int = 10, max_retries: int = 20, retry_delay: float = 1.0,
                 log_file_path: Optional[str] = None, output_dir: Optional[Path] = None,
                 test_start_date: Optional[str] = None):
        """
        Initialize the back tester.
        
        Args:
            data_path (str): Path to the CSV file with historical data
            lookback_period (int): Number of days of historical data to use for each prediction
            test_window_days (int): Size of each test window in days
            max_workers (int): Maximum number of threads for parallel LLM calls
            max_retries (int): Maximum number of retries for failed LLM calls
            retry_delay (float): Base delay between retries in seconds
            log_file_path (Optional[str]): Path to existing log file to parse results from
            output_dir (Optional[Path]): Output directory for results (will be created if not provided)
            test_start_date (Optional[str]): Specific start date for test window (format: YYYY-MM-DD)
        """
        self.data_path = data_path
        self.lookback_period = lookback_period
        self.test_window_days = test_window_days
        self.max_workers = max_workers
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.results = pd.DataFrame()
        self.log_file_path = log_file_path
        self.output_dir = output_dir
        self.test_start_date = None
        if test_start_date:
            try:
                self.test_start_date = pd.to_datetime(test_start_date)
                logger.info("Test window will start from: %s", self.test_start_date.strftime('%Y-%m-%d'))
            except Exception as e:
                logger.error("Invalid test start date format: %s. Expected YYYY-MM-DD", test_start_date)
                raise ValueError(f"Invalid test start date: {test_start_date}")
        self._lock = threading.Lock()  # For thread-safe operations
        
        # Read the full dataset once
        try:
            from utils.forecast_util import resolve_data_file_path
            resolved_path = resolve_data_file_path(data_path)
            self.full_data = pd.read_csv(resolved_path)

            # --- robust date parsing for YYYYMMDD -------------------------------------------------
            if 'dt' in self.full_data.columns:
                # 1. Convert to zero-padded 8-char strings then parse with the explicit format
                dt_series = (
                    self.full_data['dt']
                    .astype(str)           # handles int / float / object
                    .str.strip()
                    .str.zfill(8)          # guarantees length == 8
                )
                parsed_dt = pd.to_datetime(dt_series, format='%Y%m%d', errors='coerce')

                # 2. Fallback: for any unparsable rows try pandas' general parser
                na_mask = parsed_dt.isna()
                if na_mask.any():
                    parsed_dt.loc[na_mask] = pd.to_datetime(
                        dt_series[na_mask], errors='coerce'
                    )

                # 3. Validate
                if parsed_dt.isna().all():
                    logger.error("Failed to parse dates in column 'dt'; check source format")
                    raise ValueError("Invalid date format in 'dt' column")

                self.full_data['dt'] = parsed_dt

                # Logging summary
                logger.info(
                    "Dataset loaded successfully with shape: %s", self.full_data.shape
                )
                logger.info(
                    "Date range: %s to %s",
                    self.full_data['dt'].min().strftime('%Y-%m-%d'),
                    self.full_data['dt'].max().strftime('%Y-%m-%d'),
                )
                logger.info(
                    "Unique products: %d", self.full_data['goods_name'].nunique()
                )
                # logger.info("Unique cities: %d", self.full_data['city'].nunique())
                # logger.info("Unique shops: %d", self.full_data['shop_name'].nunique())
            else:
                logger.error("Date column 'dt' not found in the dataset")
                raise ValueError("Date column 'dt' not found in the dataset")
                
        except Exception as e:
            logger.error("Error loading dataset: %s", str(e))
            raise

    def create_sliding_windows(self, product_info: dict) -> List[Dict[str, Any]]:
        """
        Create sliding time windows for back testing.
        
        Args:
            product_info (dict): Dictionary containing product information
                (goods_name, city, shop_name)
                
        Returns:
            List[Dict[str, Any]]: List of dictionaries defining each test window
        """
        # Filter data for the specific product, city, store
        product_data = self.full_data[
            (self.full_data['goods_name'] == product_info['goods_name']) 
            # &
            # (self.full_data['city'] == product_info['city']) &
            # (self.full_data['shop_name'] == product_info['shop_name'])
        ].sort_values('dt')
        
        if product_data.empty:
            logger.warning("No data found for product %s", 
                         product_info['goods_name'])
            return []
        
        # Get date range as proper datetime objects
        min_date = product_data['dt'].min()
        max_date = product_data['dt'].max()
        
        # Verify dates are datetime objects and log info to help with debugging
        logger.info("Product data date range: %s to %s", 
                   min_date.strftime('%Y-%m-%d'), 
                   max_date.strftime('%Y-%m-%d'))
        
        windows = []
        
        # If test_start_date is specified, create a single window
        if self.test_start_date:
            # Check if test_start_date is within data range
            if self.test_start_date < min_date or self.test_start_date > max_date:
                logger.warning("Test start date %s is outside data range for product %s", 
                             self.test_start_date.strftime('%Y-%m-%d'), 
                             product_info['goods_name'])
                return []
            
            # Calculate available lookback period
            available_lookback_days = (self.test_start_date - min_date).days
            if available_lookback_days <= 0:
                logger.warning("No historical data available before test start date for product %s", 
                             product_info['goods_name'])
                return []
            
            # Use all available history or the specified lookback period, whichever is smaller
            actual_lookback_days = min(available_lookback_days, self.lookback_period)
            logger.info("Product %s: Using %d days of history (requested: %d, available: %d)", 
                       product_info['goods_name'], actual_lookback_days, 
                       self.lookback_period, available_lookback_days)
            
            # Check if we have enough future data for the test window
            window_end = self.test_start_date + timedelta(days=self.test_window_days - 1)
            if window_end > max_date:
                # Adjust window end to available data
                window_end = max_date
                actual_window_days = (window_end - self.test_start_date).days + 1
                logger.warning("Adjusted test window to %d days due to data availability", 
                             actual_window_days)
            
            # Create single window with all available history
            windows.append({
                'history_start': min_date,
                'history_end': self.test_start_date - timedelta(days=1),
                'test_start': self.test_start_date,
                'test_end': window_end,
                'product_info': product_info,
                'actual_lookback_days': actual_lookback_days
            })
            
            logger.info("Created single test window for %s: %s to %s with %d days of history",
                       product_info['goods_name'],
                       self.test_start_date.strftime('%Y-%m-%d'),
                       window_end.strftime('%Y-%m-%d'),
                       actual_lookback_days)
        else:
            # Original sliding window logic
            # Need enough history for first window
            test_start_date = min_date + timedelta(days=self.lookback_period)
            logger.info("First test window starts at: %s", test_start_date.strftime('%Y-%m-%d'))
            
            # Create windows
            current_start = test_start_date
            
            while current_start + timedelta(days=self.test_window_days) <= max_date:
                window_end = current_start + timedelta(days=self.test_window_days - 1)
                
                # Define the window
                windows.append({
                    'history_start': min_date,
                    'history_end': current_start - timedelta(days=1),
                    'test_start': current_start,
                    'test_end': window_end,
                    'product_info': product_info
                })
                
                # Move to next window
                current_start = current_start + timedelta(days=self.test_window_days)
        
        logger.info(f"Created {len(windows)} test windows for {product_info['goods_name']}")
        return windows
    
    def _merge_history_data_by_product(self, history_data: pd.DataFrame) -> pd.DataFrame:
        """
        Merge history data by product and date to reduce LLM input size.
        Aggregates shop-level data to product-level data for each day.
        
        Args:
            history_data (pd.DataFrame): Raw history data with shop-level records
            
        Returns:
            pd.DataFrame: Merged data aggregated by goods_name and dt
        """
        if history_data.empty:
            return history_data
        
        # Create aggregation dictionary
        agg_dict = {}
        
        # Sum columns
        sum_cols = ['sale_qty', 'sale_amt']
        for col in sum_cols:
            if col in history_data.columns:
                agg_dict[col] = 'sum'
        
        # Mean columns  
        mean_cols = ['sale_price', 'discount']
        for col in mean_cols:
            if col in history_data.columns:
                agg_dict[col] = 'mean'
        
        # Count unique cities and shops
        if 'city' in history_data.columns:
            agg_dict['city'] = 'nunique'
        if 'shop_name' in history_data.columns:
            agg_dict['shop_name'] = 'nunique'
        
        # Handle if_promotion column specially
        if 'if_promotion' in history_data.columns:
            # Calculate the percentage of shops with if_promotion = 1
            def promotion_aggregator(series):
                # Count how many shops have if_promotion = 1
                promotion_count = (series == 1).sum()
                total_count = len(series)
                # Return 1 if more than 60% have promotion, otherwise 0
                return 1 if total_count > 0 and (promotion_count / total_count) > 0.6 else 0
            
            agg_dict['if_promotion'] = promotion_aggregator
        
        if not agg_dict:
            logger.warning("No columns found for aggregation")
            return history_data
        
        # Group by goods_name and dt, aggregate columns
        try:
            grouped = history_data.groupby(['goods_name', 'dt']).agg(agg_dict).reset_index()
            
            # Rename columns for clarity
            rename_dict = {}
            if 'city' in grouped.columns:
                rename_dict['city'] = 'num_cities'
            if 'shop_name' in grouped.columns:
                rename_dict['shop_name'] = 'num_shops'
            
            if rename_dict:
                grouped = grouped.rename(columns=rename_dict)
            
            # Round mean values to 2 decimal places
            for col in mean_cols:
                if col in grouped.columns:
                    grouped[col] = grouped[col].round(2)
            
            # Add category and goods_code if available
            if 'category' in history_data.columns:
                category_map = history_data.groupby('goods_name')['category'].first()
                grouped['category'] = grouped['goods_name'].map(category_map)
                
            if 'goods_code' in history_data.columns:
                code_map = history_data.groupby('goods_name')['goods_code'].first()
                grouped['goods_code'] = grouped['goods_name'].map(code_map)
            
            # Sort by date
            grouped = grouped.sort_values('dt')
            
            logger.info(f"Merged history data from {len(history_data)} records to {len(grouped)} daily aggregations")
            return grouped
            
        except Exception as e:
            logger.error(f"Error merging history data: {str(e)}")
            return history_data
    
    def run_backtest_for_window(self, window: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run forecasting for a single test window and evaluate results.
        
        Args:
            window (Dict[str, Any]): Dictionary defining the test window
            
        Returns:
            Dict[str, Any]: Results of the back test for this window
        """
        product_info = window['product_info']
        
        # Get history and testing data
        history_data = self.full_data[
            (self.full_data['dt'] >= window['history_start']) &
            (self.full_data['dt'] <= window['history_end']) &
            (self.full_data['goods_name'] == product_info['goods_name']) 
        ]
        
        test_data = self.full_data[
            (self.full_data['dt'] >= window['test_start']) &
            (self.full_data['dt'] <= window['test_end']) &
            (self.full_data['goods_name'] == product_info['goods_name']) 
        ]
        
        if history_data.empty or test_data.empty:
            logger.warning(f"Insufficient data for window {window['test_start']} to {window['test_end']}")
            return {
                'window': window,
                'error': 'Insufficient data',
                'has_error': True
            }
        
        # Merge history data by product and date to reduce LLM input size
        logger.info(f"Original history data size: {len(history_data)} records")
        merged_history_data = self._merge_history_data_by_product(history_data)
        logger.info(f"Merged history data size: {len(merged_history_data)} records")
            
        # Calculate discount and price from product info if available
        if 'original_price' in product_info and 'sale_price' in product_info:
            original_price = product_info['original_price']
            sale_price = product_info['sale_price']
            # Calculate discount value using the formula
            avg_discount = sale_price / original_price if original_price > 0 else 0.0
            avg_price = sale_price
            logger.debug("Using product info prices - Original: %.2f, Sale: %.2f, Discount: %.2f%%", 
                        original_price, sale_price, avg_discount * 100)
        else:
            # Fallback to test data averages if product prices not available
            logger.warning("Product price info not available for %s, using test data averages", 
                         product_info['goods_name'])
            avg_discount = test_data['discount'].mean()
            avg_price = test_data['sale_price'].mean()
        
        # Create prediction task
        prediction_task = {
            'category': product_info.get('category', 'unknown'),
            'goods_name': product_info['goods_name'],
            'price': avg_price,
            'discount': avg_discount,
            'promotion_period': f"{window['test_start'].strftime('%Y-%m-%d')} ~ {window['test_end'].strftime('%Y-%m-%d')}"
        }
        
        # Convert merged history data to the format expected by construct_prompt (English column names)
        history_df = pd.DataFrame({
            'Date': merged_history_data['dt'],
            'Discount': merged_history_data['discount'],
            'Price': merged_history_data['sale_price'],
            'Sales': merged_history_data['sale_qty'],
            'On Promotion': merged_history_data['if_promotion']
        })
        
        try:
            # Construct prompt for this window
            prompt = construct_prompt(history_df, prediction_task)
            
            # Log backtest context
            backtest_context = {
                'window_start': window['test_start'].strftime('%Y-%m-%d'),
                'window_end': window['test_end'].strftime('%Y-%m-%d'),
                'history_start': window['history_start'].strftime('%Y-%m-%d'),
                'history_end': window['history_end'].strftime('%Y-%m-%d'),
                'product': product_info['goods_name'],
                'original_history_records': len(history_data),
                'merged_history_records': len(merged_history_data),
                'test_records': len(test_data)
            }
            
            backtest_prompt_logger.info(
                "BACKTEST WINDOW CONTEXT:\n" + 
                json.dumps(backtest_context, ensure_ascii=False, indent=2)
            )
            
            # Call LLM API with retry mechanism
            llm_response = self._call_llm_with_retry(prompt, prediction_task)
            
            # Log the raw LLM response for debugging
            backtest_prompt_logger.info(
                "RAW LLM RESPONSE:\n" + 
                (llm_response if isinstance(llm_response, str) else json.dumps(llm_response, ensure_ascii=False, indent=2))
            )
            
            # Convert to JSON string (if it's not already)
            if not isinstance(llm_response, str):
                llm_response_str = json.dumps(llm_response)
            else:
                llm_response_str = llm_response
                
            # Parse the response
            parsed_response = parse_llm_response(llm_response_str)
            
            # Log the parsed response for debugging
            backtest_prompt_logger.info(
                "PARSED LLM RESPONSE:\n" + 
                json.dumps(parsed_response, ensure_ascii=False, indent=2) if parsed_response else "None"
            )
            
            # Extract predicted sales
            predicted_sales = self._extract_predicted_sales(parsed_response)
            
            # Get actual sales for the test period
            actual_sales = test_data['sale_qty'].sum()
            
            # Calculate errors
            error_metrics = self._calculate_error_metrics(actual_sales, predicted_sales)
            
            # Log backtest results with complete context
            backtest_result = {
                'product_info': {
                    'goods_name': product_info['goods_name'],
                    'category': product_info.get('category', 'unknown')
                },
                'time_range': {
                    'window_start': window['test_start'].strftime('%Y-%m-%d'),
                    'window_end': window['test_end'].strftime('%Y-%m-%d'),
                    'history_start': window['history_start'].strftime('%Y-%m-%d'),
                    'history_end': window['history_end'].strftime('%Y-%m-%d')
                },
                'window': f"{window['test_start'].strftime('%Y-%m-%d')} to {window['test_end'].strftime('%Y-%m-%d')}",
                'context': {
                    'original_history_records': len(history_data),
                    'merged_history_records': len(merged_history_data),
                    'test_records': len(test_data),
                    'avg_discount': avg_discount,
                    'avg_price': avg_price,
                    'promotion_period': prediction_task['promotion_period']
                },
                'actual_sales': actual_sales,
                'predicted_sales': predicted_sales,
                'error_metrics': error_metrics
            }
            
            backtest_prompt_logger.info(
                "BACKTEST RESULT:\n" + 
                json.dumps(backtest_result, ensure_ascii=False, indent=2)
            )
            
            # Daily predictions if available
            daily_predictions = self._extract_daily_predictions(parsed_response)
            daily_actuals = test_data[['dt', 'sale_qty']].set_index('dt').to_dict()['sale_qty']
            
            # Return results
            return {
                'window': window,
                'prediction_task': prediction_task,
                'actual_sales': actual_sales,
                'predicted_sales': predicted_sales,
                'error_metrics': error_metrics,
                'daily_predictions': daily_predictions,
                'daily_actuals': daily_actuals,
                'has_error': False
            }
            
        except Exception as e:
            raise
            # logger.error(f"Error in backtest for window {window['test_start']} to {window['test_end']}: {str(e)}")
            
            # # Log the error
            # backtest_prompt_logger.error(
            #     f"BACKTEST ERROR:\n" +
            #     f"Window: {window['test_start'].strftime('%Y-%m-%d')} to {window['test_end'].strftime('%Y-%m-%d')}\n" +
            #     f"Product: {product_info['goods_name']}\n" +
            #     f"Error: {str(e)}"
            # )
            
            # return {
            #     'window': window,
            #     'error': str(e),
            #     'has_error': True
            # }
    
    def _call_llm_with_retry(self, prompt: str, prediction_task: dict) -> str | dict:
        """
        Call LLM API with retry mechanism for handling 429 errors and other failures.
        
        Args:
            prompt (str): The prompt to send to the LLM
            prediction_task (dict): The prediction task information
            
        Returns:
            str | dict: LLM response
            
        Raises:
            Exception: If all retries are exhausted
        """
        for attempt in range(self.max_retries):
            try:
                # Call the original LLM API function
                response = call_llm_api(prompt, prediction_task)
                return response
                
            except Exception as e:
                error_msg = str(e).lower()
                
                # Check if it's a retry-worthy error
                is_retry_worthy = (
                    # Rate limit errors
                    '429' in error_msg or 
                    'rate limit' in error_msg or
                    'too many requests' in error_msg or
                    # Server errors
                    '500' in error_msg or
                    '502' in error_msg or
                    '503' in error_msg or
                    '504' in error_msg or
                    'server error' in error_msg or
                    'gateway timeout' in error_msg or
                    'internal server error' in error_msg or
                    # Timeout and connection errors
                    'timeout' in error_msg or
                    'stream timeout' in error_msg or
                    'connection' in error_msg or
                    'httpstatuserror' in error_msg or
                    'httpx' in error_msg or
                    # Network errors
                    'network' in error_msg or
                    'dns' in error_msg or
                    'ssl' in error_msg
                )
                
                if not is_retry_worthy or attempt == self.max_retries - 1:
                    logger.error("LLM API call failed after %d attempts: %s", attempt + 1, str(e))
                    raise e
                
                # Calculate exponential backoff with jitter
                delay = self.retry_delay * (2 ** attempt) + random.uniform(0, 1)
                logger.warning("LLM API call failed (attempt %d/%d): %s. Retrying in %.2f seconds...", 
                             attempt + 1, self.max_retries, str(e), delay)
                time.sleep(delay)
        
        raise Exception("All retry attempts exhausted")
    
    def _extract_predicted_sales(self, parsed_response: Dict[str, Any]) -> float:
        """
        Extract the predicted sales from the parsed LLM response.
        
        Args:
            parsed_response (Dict[str, Any]): Parsed response from the LLM
            
        Returns:
            float: Total predicted sales
        """
        if parsed_response is None:
            logger.warning("Parsed response is None")
            return 0.0
        
        # Log what we're looking at
        logger.debug("Attempting to extract predicted sales from response with keys: %s", 
                    list(parsed_response.keys()) if isinstance(parsed_response, dict) else type(parsed_response))
        
        # Check if response contains raw_forecast_text that needs parsing
        if 'raw_forecast_text' in parsed_response and isinstance(parsed_response['raw_forecast_text'], str):
            try:
                import ast
                # Parse the string representation of the forecast
                forecast_data = ast.literal_eval(parsed_response['raw_forecast_text'])
                
                # Directly extract forecast data if available
                if isinstance(forecast_data, dict) and 'forecast' in forecast_data and isinstance(forecast_data['forecast'], list):
                    total = 0.0
                    found_sales = False
                    for day in forecast_data['forecast']:
                        # Try multiple possible field names
                        for field in ['sales', 'predicted_sales', 'predicted_volume', 'volume', 'quantity', 'sales_volume']:
                            if field in day:
                                total += float(day[field])
                                found_sales = True
                                break
                    if found_sales:
                        logger.debug("Extracted total sales from raw_forecast_text.forecast: %f", total)
                        return total
            except (ValueError, SyntaxError) as e:
                logger.warning("Failed to parse raw_forecast_text: %s", str(e))
        
        # 1. Check for 'forecast' as a list with daily predictions
        if 'forecast' in parsed_response and isinstance(parsed_response['forecast'], list):
            total = 0.0
            found_sales = False
            for day in parsed_response['forecast']:
                # Try multiple possible field names
                for field in ['sales', 'predicted_sales', 'predicted_volume', 'volume', 'quantity', 'sales_volume']:
                    if field in day:
                        total += float(day[field])
                        found_sales = True
                        break
            if found_sales:  # Changed from checking total > 0
                logger.debug("Extracted total sales from forecast list: %f", total)
                return total
                
        # 2. Check for 'predictions' list
        if 'predictions' in parsed_response and isinstance(parsed_response['predictions'], list):
            total = 0.0
            found_sales = False
            for day in parsed_response['predictions']:
                for field in ['predicted_volume', 'sales', 'predicted_sales', 'volume', 'quantity', 'sales_volume']:
                    if field in day:
                        total += float(day[field])
                        found_sales = True
                        break
            if found_sales:
                logger.debug("Extracted total sales from predictions list: %f", total)
                return total
            
        # 3. Check for 'forecast_sales' list 
        if 'forecast_sales' in parsed_response and isinstance(parsed_response['forecast_sales'], list):
            total = 0.0
            found_sales = False
            for day in parsed_response['forecast_sales']:
                for field in ['sales', 'predicted_sales', 'predicted_volume', 'volume', 'quantity', 'sales_volume']:
                    if field in day:
                        total += float(day[field])
                        found_sales = True
                        break
            if found_sales:
                logger.debug("Extracted total sales from forecast_sales list: %f", total)
                return total
            
        # 4. Check for daily_forecast or daily_predictions
        for key in ['daily_forecast', 'daily_predictions', 'daily_sales']:
            if key in parsed_response and isinstance(parsed_response[key], list):
                total = 0.0
                found_sales = False
                for day in parsed_response[key]:
                    for field in ['sales', 'predicted_sales', 'predicted_volume', 'volume', 'quantity', 'value']:
                        if field in day:
                            total += float(day[field])
                            found_sales = True
                            break
                if found_sales:
                    logger.debug("Extracted total sales from %s: %f", key, total)
                    return total
        
        # 5. Check for summary fields at the root level
        for field in ['total_sales', 'total_predicted_sales', 'total_volume', 'total_forecast', 'total']:
            if field in parsed_response:
                total = float(parsed_response[field])
                logger.debug("Extracted %s from root: %f", field, total)
                return total
        
        # 6. Check if the response itself is a list (direct daily predictions)
        if isinstance(parsed_response, list):
            total = 0.0
            found_sales = False
            for item in parsed_response:
                if isinstance(item, dict):
                    for field in ['sales', 'predicted_sales', 'predicted_volume', 'volume', 'quantity']:
                        if field in item:
                            total += float(item[field])
                            found_sales = True
                            break
                elif isinstance(item, (int, float)):
                    total += float(item)
                    found_sales = True
            if found_sales:
                logger.debug("Extracted total from list response: %f", total)
                return total
            
        # If we couldn't extract anything, log the full structure
        logger.warning("Could not extract predicted sales from response structure: %s", 
                      json.dumps(parsed_response, ensure_ascii=False, indent=2) if isinstance(parsed_response, dict) else str(parsed_response))
        return 0.0
        
    def _extract_daily_predictions(self, parsed_response: Dict[str, Any]) -> Dict[str, float]:
        """
        Extract daily sales predictions if available.
        """
        if parsed_response is None:
            return {}

        # 1. Original schema
        if 'forecast_sales' in parsed_response and isinstance(parsed_response['forecast_sales'], list):
            daily_forecasts = {}
            for day in parsed_response['forecast_sales']:
                if 'date' in day and 'sales' in day:
                    try:
                        date = pd.to_datetime(day['date'])
                        daily_forecasts[date] = float(day['sales'])
                    except (ValueError, TypeError):
                        continue
            return daily_forecasts

        # 2. New: support for 'predictions' list
        if 'predictions' in parsed_response and isinstance(parsed_response['predictions'], list):
            return {
                pd.to_datetime(day['date']): float(
                    day.get('predicted_volume', day.get('sales', 0))
                )
                for day in parsed_response['predictions'] if 'date' in day
            }

        # 3. New: support for list-based 'forecast'
        if 'forecast' in parsed_response and isinstance(parsed_response['forecast'], list):
            return {
                pd.to_datetime(day['date']): float(
                    day.get('predicted_sales',
                            day.get('sales',
                                    day.get('predicted_volume', 0)))
                )
                for day in parsed_response['forecast'] if 'date' in day
            }

        return {}
    
    def _calculate_error_metrics(self, actual: float, predicted: float) -> Dict[str, float]:
        """
        Calculate error metrics between actual and predicted values.
        
        Args:
            actual (float): Actual sales value
            predicted (float): Predicted sales value
            
        Returns:
            Dict[str, float]: Dictionary of error metrics
        """
        if actual == 0:
            mape = float('inf') if predicted != 0 else 0.0
        else:
            mape = abs((actual - predicted) / actual) * 100
            
        mae = abs(actual - predicted)
        mse = (actual - predicted) ** 2
        
        # R2 requires multiple points, so it's not applicable for a single prediction point
        # We'll return 0 for now
        r2 = 0.0
        
        return {
            'MAE': mae,
            'MSE': mse,
            'MAPE': mape,
            'R2': r2
        }
    
    def run_backtest(self, products: List[Dict[str, Any]]) -> pd.DataFrame:
        """
        Run back testing for multiple products with parallel processing.
        
        Args:
            products (List[Dict[str, Any]]): List of dictionaries with product information
            
        Returns:
            pd.DataFrame: Results of the back testing
        """
        all_results = []
        
        # Collect all windows from all products
        all_windows = []
        for product in products:
            logger.info("Creating windows for product: %s", product['goods_name'])
            windows = self.create_sliding_windows(product)
            all_windows.extend(windows)
        
        if not all_windows:
            logger.warning("No valid windows generated for any product")
            return pd.DataFrame()
        
        logger.info("Starting parallel execution of %d windows using %d workers", 
                   len(all_windows), self.max_workers)
        
        # Process windows in parallel using ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all tasks
            future_to_window = {
                executor.submit(self.run_backtest_for_window, window): window 
                for window in all_windows
            }
            
            # Collect results as they complete
            completed_count = 0
            for future in as_completed(future_to_window):
                window = future_to_window[future]
                try:
                    result = future.result()
                    
                    if not result.get('has_error', True):
                        # Thread-safe access to shared state
                        with self._lock:
                            result['goods_name'] = window['product_info']['goods_name']
                            result['category'] = window['product_info'].get('category', 'unknown')
                            # result['city'] = window['product_info']['city']
                            # result['shop_name'] = window['product_info']['shop_name']
                            all_results.append(result)
                    
                    completed_count += 1
                    if completed_count % 10 == 0:  # Log progress every 10 completions
                        logger.info("Completed %d/%d windows", completed_count, len(all_windows))
                        
                except Exception as e:
                    logger.error("Window execution failed for %s: %s", 
                               window['product_info']['goods_name'], str(e))
                    raise
        
        logger.info("Parallel execution completed. Processing %d valid results", len(all_results))
        
        # Convert results to DataFrame
        if not all_results:
            logger.warning("No valid backtest results generated")
            return pd.DataFrame()
            
        # Create summary DataFrame
        results_df = pd.DataFrame([
            {
                'goods_name': r['goods_name'],
                'category': r['category'],
                # 'city': r['city'],
                # 'shop_name': r['shop_name'],
                'window_start': r['window']['test_start'],
                'window_end': r['window']['test_end'],
                'discount': r['prediction_task']['discount'],
                'price': r['prediction_task']['price'],
                'actual_sales': r['actual_sales'],
                'predicted_sales': r['predicted_sales'],
                'MAE': r['error_metrics']['MAE'],
                'MSE': r['error_metrics']['MSE'],
                'MAPE': r['error_metrics']['MAPE'],
                'R2': r['error_metrics']['R2']
            }
            for r in all_results
        ])
        
        self.results = results_df
        return results_df
    
    def generate_summary_report(self) -> Dict[str, Any]:
        """
        Generate summary statistics from back testing results.
        
        Returns:
            Dict[str, Any]: Dictionary containing summary statistics
        """
        if self.results.empty:
            return {"error": "No results available"}
            
        # Overall metrics
        overall_metrics = {
            'total_windows': len(self.results),
            'total_products': self.results['goods_name'].nunique(),
            'average_MAE': self.results['MAE'].mean(),
            'average_MSE': self.results['MSE'].mean(),
            'average_MAPE': self.results['MAPE'].mean(),
            'median_MAPE': self.results['MAPE'].median(),
        }
        
        # Per-product metrics
        product_metrics = self.results.groupby('goods_name').agg({
            'MAE': 'mean',
            'MSE': 'mean',
            'MAPE': 'mean',
            'actual_sales': 'sum',
            'predicted_sales': 'sum',
            'window_start': 'count'
        }).rename(columns={'window_start': 'count'}).reset_index()
        
        # Per-category metrics
        category_metrics = self.results.groupby('category').agg({
            'MAE': 'mean',
            'MSE': 'mean',
            'MAPE': 'mean',
            'actual_sales': 'sum',
            'predicted_sales': 'sum',
            'window_start': 'count'
        }).rename(columns={'window_start': 'count'}).reset_index()
        
        # Convert to dictionary for JSON serialization
        product_metrics_dict = product_metrics.to_dict('records')
        category_metrics_dict = category_metrics.to_dict('records')
        
        return {
            'overall_metrics': overall_metrics,
            'product_metrics': product_metrics_dict,
            'category_metrics': category_metrics_dict
        }
    
    def _configure_visual_fonts(self) -> None:
        """
        Configure matplotlib to render Chinese characters correctly.
        This requires appropriate fonts to be installed on the system.
        
        For Ubuntu, install with: 
        sudo apt install fonts-wqy-microhei fonts-wqy-zenhei fonts-noto-cjk
        """
        import matplotlib
        from matplotlib import font_manager as fm
        import platform
        
        # Try to find a suitable font for Chinese characters
        if platform.system() == 'Linux':
            # Fonts commonly available in Linux (especially after installing the recommended packages)
            preferred_fonts = ['WenQuanYi Micro Hei', 'Noto Sans CJK SC', 'WenQuanYi Zen Hei', 
                              'SimHei', 'Microsoft YaHei', 'PingFang SC', 'Arial Unicode MS']
        else:
            # Windows and Mac fonts
            preferred_fonts = ['SimHei', 'Microsoft YaHei', 'PingFang SC', 'Arial Unicode MS', 'STSong']
        
        # Get font names in a case-insensitive way
        available_fonts = {f.name.lower(): f.name for f in fm.fontManager.ttflist}
        
        font_found = False
        for font in preferred_fonts:
            if font.lower() in available_fonts:
                actual_name = available_fonts[font.lower()]
                plt.rcParams['font.sans-serif'] = [actual_name] + plt.rcParams.get('font.sans-serif', [])
                font_found = True
                logger.info("Using font %s for visualization", actual_name)
                break
        
        if not font_found:
            logger.warning("No suitable font found for Chinese characters. Please install fonts-wqy-microhei, "
                          "fonts-wqy-zenhei, or fonts-noto-cjk packages.")
        
        # Debugging information - list available fonts that might work with Chinese
        if logger.getEffectiveLevel() <= logging.DEBUG:
            cjk_related = [f.name for f in fm.fontManager.ttflist 
                           if any(x in f.name.lower() for x in ['cjk', 'chinese', 'cn', 'han', 'sans', 'wqy', 'micro', 'hei'])]
            logger.debug("Potential CJK fonts found: %s", cjk_related)
        
        # Ensure minus sign renders correctly
        plt.rcParams['axes.unicode_minus'] = False

    def visualize_results(self, output_dir: Optional[str] = None):
        """
        Create visualizations of backtest results using BacktestLogAnalyzer.
        
        Args:
            output_dir (str): Directory to save visualization files (uses instance output_dir if not provided)
        """
        if self.results.empty:
            logger.warning("No results to visualize")
            return
        
        # Use provided output_dir or instance output_dir
        if output_dir is None:
            if self.output_dir is None:
                # Create default timestamped directory if none provided
                self.output_dir = create_timestamped_output_dir()
            output_dir = str(self.output_dir)
        else:
            # Ensure output_dir is a Path object
            output_dir = str(Path(output_dir))
            
        # Create output directory if it doesn't exist
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # First, ensure we have the backtest log file
        if hasattr(self, 'log_file_path') and self.log_file_path:
            log_path = self.log_file_path
        else:
            # Use the default log file from the current session
            log_files = list(log_dir.glob('backtest_prompts_responses_*.log'))
            if log_files:
                # Use the most recent log file
                log_path = sorted(log_files)[-1]
            else:
                logger.warning("No backtest log file found, generating basic visualizations only")
                # Fall back to basic visualizations
                return
        
        # Use BacktestLogAnalyzer for comprehensive report generation if available
        if HAS_LOG_ANALYZER and BacktestLogAnalyzer:
            logger.info("Using BacktestLogAnalyzer to generate comprehensive report")
            
            try:
                # Create analyzer instance
                analyzer = BacktestLogAnalyzer(str(log_path))
                
                # Parse log file
                logger.info("解析回测日志文件...")
                analyzer.parse_log_file()
                
                # Calculate statistics
                logger.info("计算统计数据...")
                analyzer.calculate_summary_statistics()
                
                # Generate markdown report with Chinese content and visualizations
                report_path = Path(output_dir) / 'backtest_analysis_report.md'
                logger.info("生成综合分析报告...")
                analyzer.generate_markdown_report(str(report_path))
                
                logger.info("综合分析报告已生成：%s", report_path)
                
            except Exception as e:
                logger.error("Failed to generate report using BacktestLogAnalyzer: %s", str(e))
                logger.info("Falling back to basic results export")
        else:
            logger.info("BacktestLogAnalyzer not available, using basic results export")
        
        # Always save the raw results and summary
        self.results.to_csv(f"{output_dir}/backtest_results_detail.csv", index=False, encoding='utf-8')
        
        # Generate summary report JSON
        summary = self.generate_summary_report()
        with open(f"{output_dir}/backtest_summary.json", 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    
    def parse_backtest_from_log(self, log_file_path: str) -> pd.DataFrame:
        """
        Parse backtest results from an existing log file.
        
        Args:
            log_file_path (str): Path to the backtest log file
            
        Returns:
            pd.DataFrame: Parsed backtest results
        """
        logger.info("Parsing backtest results from log file: %s", log_file_path)
        
        try:
            with open(log_file_path, 'r', encoding='utf-8') as f:
                log_content = f.read()
        except FileNotFoundError:
            logger.error("Log file not found: %s", log_file_path)
            raise
        except Exception as e:
            logger.error("Error reading log file %s: %s", log_file_path, str(e))
            raise
        
        # Split log into sections
        sections = log_content.split('=' * 80)
        
        contexts = {}
        results = []
        
        for section in sections:
            if not section.strip():
                continue
                
            lines = section.strip().split('\n')
            if len(lines) < 2:
                continue
                
            header_line = lines[1] if len(lines) > 1 else lines[0]
            
            try:
                if 'BACKTEST WINDOW CONTEXT:' in section:
                    # Extract context information
                    json_start = section.find('{')
                    if json_start != -1:
                        json_str = section[json_start:]
                        context_data = json.loads(json_str)
                        
                        # Create unique key for this window
                        window_key = (
                            context_data['product'],
                            context_data['city'], 
                            context_data['shop'],
                            context_data['window_start'],
                            context_data['window_end']
                        )
                        contexts[window_key] = context_data
                
                elif 'BACKTEST RESULT:' in section:
                    # Extract result information
                    json_start = section.find('{')
                    if json_start != -1:
                        json_str = section[json_start:]
                        result_data = json.loads(json_str)
                        
                        # Extract window dates from result
                        window_str = result_data.get('window', '')
                        if ' to ' in window_str:
                            start_str, end_str = window_str.split(' to ')
                            
                            # Try to find matching context
                            matching_context = None
                            for key, context in contexts.items():
                                if (context['window_start'] == start_str and 
                                    context['window_end'] == end_str):
                                    matching_context = context
                                    break
                            
                            if matching_context:
                                # Combine context and result data
                                combined_result = {
                                    'goods_name': matching_context['product'],
                                    'city': matching_context['city'],
                                    'shop_name': matching_context['shop'],
                                    'window_start': pd.to_datetime(matching_context['window_start']),
                                    'window_end': pd.to_datetime(matching_context['window_end']),
                                    'actual_sales': result_data.get('actual_sales', 0),
                                    'predicted_sales': result_data.get('predicted_sales', 0),
                                    'category': 'unknown',  # Not available in log
                                    'discount': 0.0,  # Not available in log  
                                    'price': 0.0,  # Not available in log
                                }
                                
                                # Calculate error metrics
                                actual = combined_result['actual_sales']
                                predicted = combined_result['predicted_sales']
                                error_metrics = self._calculate_error_metrics(actual, predicted)
                                combined_result.update(error_metrics)
                                
                                results.append(combined_result)
                            else:
                                logger.warning("No matching context found for result window: %s", window_str)
                                
            except json.JSONDecodeError as e:
                logger.warning("Failed to parse JSON in log section: %s", str(e))
                continue
            except Exception as e:
                logger.warning("Error processing log section: %s", str(e))
                continue
        
        if not results:
            logger.warning("No valid results found in log file")
            return pd.DataFrame()
        
        results_df = pd.DataFrame(results)
        logger.info("Successfully parsed %d results from log file", len(results_df))
        
        return results_df
    
    def run_backtest_from_log(self) -> pd.DataFrame:
        """
        Generate backtest results from existing log file.
        
        Returns:
            pd.DataFrame: Results parsed from log file
        """
        if not self.log_file_path:
            raise ValueError("No log file path provided")
            
        self.results = self.parse_backtest_from_log(self.log_file_path)
        return self.results

def run_backtest(
    data_path: str,
    products: List[Dict[str, Any]],
    lookback_period: int = 365,
    test_window_days: int = 14,
    output_dir: Optional[str] = None,
    log_file_path: Optional[str] = None,
    test_start_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Run a complete back testing process for the given products.
    
    Args:
        data_path (str): Path to the CSV file with historical data
        products (List[Dict[str, Any]]): List of product information dictionaries
        lookback_period (int): Number of days of historical data to use for each prediction
        test_window_days (int): Size of each test window in days
        output_dir (str): Directory to save results and visualizations (will create timestamped subdirectory if not provided)
        log_file_path (Optional[str]): Path to existing log file to parse results from
        test_start_date (Optional[str]): Specific start date for test window (format: YYYY-MM-DD)
        
    Returns:
        Dict[str, Any]: Summary report of backtest results
    """
    # Create timestamped output directory
    if output_dir is None:
        actual_output_dir = create_timestamped_output_dir()
    else:
        # If output_dir is provided, create a timestamped subdirectory within it
        actual_output_dir = create_timestamped_output_dir(output_dir)
    
    # Log backtest configuration
    logger.info("Starting backtest with configuration:")
    logger.info("Data path: %s", data_path)
    logger.info("Lookback period: %d days", lookback_period)
    logger.info("Test window size: %d days", test_window_days)
    logger.info("Number of products: %d", len(products))
    logger.info("Output directory: %s", actual_output_dir)
    if test_start_date:
        logger.info("Test start date: %s", test_start_date)
    if log_file_path:
        logger.info("Using existing log file: %s", log_file_path)
    
    # Create backtester
    backtester = ForecastBackTester(
        data_path=data_path,
        lookback_period=lookback_period,
        test_window_days=test_window_days,
        log_file_path=log_file_path,
        output_dir=actual_output_dir,
        test_start_date=test_start_date
    )
    
    # Run backtest from log or execute new backtest
    if log_file_path:
        logger.info("Parsing results from existing log file")
        results = backtester.run_backtest_from_log()
    else:
        logger.info("Running new backtest with LLM calls")
        results = backtester.run_backtest(products)
    
    if results.empty:
        logger.error("No valid backtest results generated")
        return {"error": "No valid backtest results generated", "output_dir": str(actual_output_dir)}
    
    # Generate visualizations in the timestamped directory
    backtester.visualize_results(str(actual_output_dir))
    
    # Log summary
    summary = backtester.generate_summary_report()
    summary['output_directory'] = str(actual_output_dir)
    
    logger.info("Backtest completed. Summary:")
    logger.info("Total windows tested: %d", summary['overall_metrics']['total_windows'])
    logger.info("Average MAPE: %.2f%%", summary['overall_metrics']['average_MAPE'])
    logger.info("Results saved to: %s", actual_output_dir)
    if not log_file_path:
        logger.info("Logs saved to: %s", str(log_dir))
    
    # Save metadata about the backtest run
    metadata = {
        'timestamp': datetime.now().isoformat(),
        'data_path': data_path,
        'lookback_period': lookback_period,
        'test_window_days': test_window_days,
        'num_products': len(products),
        'products': products,
        'log_file_path': log_file_path,
        'output_directory': str(actual_output_dir),
        'test_start_date': test_start_date,
        'summary': summary
    }
    
    metadata_path = actual_output_dir / 'backtest_metadata.json'
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    logger.info("Backtest metadata saved to: %s", metadata_path)
    
    # Return summary report
    return summary

if __name__ == "__main__":
    import argparse
    
    # Set up argument parser
    parser = argparse.ArgumentParser(description='Run forecast backtesting')
    parser.add_argument('--data', type=str, default='../merged_by_product.csv',
                        help='Path to the data CSV file')
    parser.add_argument('--products-json', type=str, default='input_data/products/test_products.json',
                        help='Path to the JSON file containing test products')
    parser.add_argument('--lookback', type=int, default=365,
                        help='Number of days of historical data to use')
    parser.add_argument('--window', type=int, default=14,
                        help='Test window size in days')
    parser.add_argument('--output', type=str, default='./backtest_results',
                        help='Base output directory for results (will create timestamped subdirectory)')
    parser.add_argument('--from-log', type=str, default=None,
                        help='Path to existing log file to parse results from (skips LLM calls)')
    parser.add_argument('--test-start-date', type=str, default=None,
                        help='Specific start date for test window (format: YYYY-MM-DD). When set, uses all available history data.')
    
    args = parser.parse_args()
    
    # Read products from JSON file (skip if processing from log)
    products = []
    if not args.from_log:
        json_path = Path(args.products_json)
        
        if not json_path.exists():
            logger.error("Test products JSON file not found at %s", json_path)
            logger.info("Please run forecast_util.py first to generate test_products.json")
            exit(1)
        
        try:
            with open(json_path, 'r', encoding='utf-8') as f:
                products = json.load(f)
            
            logger.info("Loaded %d products from %s", len(products), json_path)
            
            # Display first few products as examples
            logger.info("Example products:")
            for i, product in enumerate(products[:3]):
                logger.info("  Product %d: %s (%s)", 
                           i+1, 
                           product['goods_name'],
                           product['category'],
                           )
            
            if len(products) > 3:
                logger.info("  ... and %d more products", len(products) - 3)
                
        except json.JSONDecodeError as e:
            logger.error("Error parsing JSON file %s: %s", json_path, str(e))
            exit(1)
        except Exception as e:
            logger.error("Error reading products from %s: %s", json_path, str(e))
            exit(1)
        
        # Check if products list is empty
        if not products:
            logger.error("No products found in %s", json_path)
            exit(1)
    else:
        logger.info("Processing from log file, skipping product JSON loading")
    
    # Run backtest
    logger.info("Starting backtest process")
    summary = run_backtest(
        data_path=args.data,
        products=products,
        lookback_period=args.lookback,
        test_window_days=args.window,
        output_dir=args.output,
        log_file_path=args.from_log,
        test_start_date=args.test_start_date
    )
    
    # Print summary
    logger.info("Backtest complete")
    if "error" in summary:
        logger.error("Backtest failed: %s", summary["error"])
    else:
        logger.info("Overall MAPE: %.2f%%", summary['overall_metrics']['average_MAPE'])
        logger.info("Results saved to %s", args.output)
