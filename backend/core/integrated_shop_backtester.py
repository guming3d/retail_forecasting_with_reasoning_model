#!/usr/bin/env python3
"""
Integrated Shop-Level Forecasting Backtest System

This module provides comprehensive backtesting capabilities that combine:
1. Product-level total sales forecasting
2. Shop-level percentage distribution forecasting
3. Shop-level absolute sales validation

The system validates forecast accuracy at multiple levels and provides detailed
shop-by-shop performance analysis.
"""

import pandas as pd
import numpy as np
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from dataclasses import dataclass
from collections import defaultdict
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.font_manager as fm

# Import from existing modules
from forecasting_system import (
    read_and_filter_data, construct_prompt, call_llm_api, 
    parse_llm_response, log_prompt_response
)
from forecast_store_percentage import ShopPercentageForecaster, PercentageForecastTask
from forecast_backtester import ForecastBackTester, create_timestamped_output_dir

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class ShopLevelMetrics:
    """Metrics for individual shop forecasting performance."""
    shop_code: str
    shop_name: str
    actual_sales: float
    predicted_sales: float
    predicted_percentage: float
    actual_percentage: float
    mae: float
    mse: float
    mape: float
    percentage_error: float

@dataclass
class IntegratedBacktestResult:
    """Results from integrated backtest containing multiple validation levels."""
    window_start: str
    window_end: str
    product_info: Dict[str, Any]
    
    # Product-level results
    total_actual_sales: float
    total_predicted_sales: float
    product_level_mae: float
    product_level_mape: float
    
    # Shop-level results
    shop_metrics: List[ShopLevelMetrics]
    
    # Distribution-level results
    percentage_mae: float  # Average error in percentage predictions
    percentage_mse: float
    distribution_accuracy: float  # How well percentage distribution matches reality
    
    # Validation flags
    has_product_forecast: bool
    has_percentage_forecast: bool
    has_error: bool
    error_message: Optional[str] = None

class IntegratedShopBacktester:
    """
    Main class for integrated shop-level forecasting backtest.
    
    Combines product forecasting and shop percentage distribution to create
    shop-level predictions and validate against actual shop-level sales.
    """
    
    def __init__(self, data_path: str, lookback_period: int = 365, 
                 test_window_days: int = 14, max_workers: int = 5,
                 output_dir: Optional[Path] = None, max_windows: Optional[int] = None):
        """
        Initialize the integrated backtester.
        
        Args:
            data_path (str): Path to the CSV data file
            lookback_period (int): Days of historical data for forecasting
            test_window_days (int): Size of test window in days
            max_workers (int): Maximum number of threads for parallel processing
            output_dir (Optional[Path]): Output directory for results
            max_windows (int): Maximum number of test windows per product (None for all)
        """
        self.data_path = data_path
        self.lookback_period = lookback_period
        self.test_window_days = test_window_days
        self.max_workers = max_workers
        self.max_windows = max_windows
        self.output_dir = output_dir or create_timestamped_output_dir("./integrated_backtest_results")
        
        # Initialize component systems
        self.product_backtester = ForecastBackTester(
            data_path=data_path,
            lookback_period=lookback_period,
            test_window_days=test_window_days,
            max_workers=1,  # We'll handle parallelization at this level
            output_dir=self.output_dir
        )
        
        self.percentage_forecaster = ShopPercentageForecaster(data_path)
        
        # Load data once
        self.full_data = self.product_backtester.full_data.copy()
        
        # Thread safety
        self._lock = threading.Lock()
        self.results = []
    
    def create_integrated_test_windows(self, product_info: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Create test windows for integrated backtesting.
        
        Args:
            product_info (Dict[str, Any]): Product information
            
        Returns:
            List[Dict[str, Any]]: List of test windows
        """
        # Reuse the existing window creation logic from product backtester
        return self.product_backtester.create_sliding_windows(product_info)
    
    def run_integrated_forecast_for_window(self, window: Dict[str, Any]) -> IntegratedBacktestResult:
        """
        Run integrated forecast (product + shop distribution) for a single window.
        
        Args:
            window (Dict[str, Any]): Test window definition
            
        Returns:
            IntegratedBacktestResult: Comprehensive results for this window
        """
        product_info = window['product_info']
        goods_name = product_info['goods_name']
        
        logger.info(f"Processing window {window['test_start']} to {window['test_end']} for {goods_name}")
        
        try:
            # Step 1: Get product-level forecast
            product_result = self.product_backtester.run_backtest_for_window(window)
            
            if product_result.get('has_error', True):
                return IntegratedBacktestResult(
                    window_start=window['test_start'].strftime('%Y-%m-%d'),
                    window_end=window['test_end'].strftime('%Y-%m-%d'),
                    product_info=product_info,
                    total_actual_sales=0,
                    total_predicted_sales=0,
                    product_level_mae=0,
                    product_level_mape=0,
                    shop_metrics=[],
                    percentage_mae=0,
                    percentage_mse=0,
                    distribution_accuracy=0,
                    has_product_forecast=False,
                    has_percentage_forecast=False,
                    has_error=True,
                    error_message=product_result.get('error', 'Product forecast failed')
                )
            
            # Step 2: Get shop percentage distribution forecast
            promotion_period = f"{window['test_start'].strftime('%Y-%m-%d')}~{window['test_end'].strftime('%Y-%m-%d')}"
            
            # Use goods_name to get percentage forecast (more reliable than code)
            # Pass test_start as reference_date for proper historical data lookup
            percentage_result = self.percentage_forecaster.forecast_shop_percentages(
                goods_identifier=goods_name,
                promotion_period=promotion_period,
                identifier_type='name',
                lookback_months=3,  # Use 3 months for percentage patterns
                reference_date=window['test_start']
            )
            
            if 'error' in percentage_result:
                logger.warning(f"Percentage forecast failed for {goods_name}: {percentage_result['error']}")
                return IntegratedBacktestResult(
                    window_start=window['test_start'].strftime('%Y-%m-%d'),
                    window_end=window['test_end'].strftime('%Y-%m-%d'),
                    product_info=product_info,
                    total_actual_sales=product_result.get('actual_sales', 0),
                    total_predicted_sales=product_result.get('predicted_sales', 0),
                    product_level_mae=product_result.get('error_metrics', {}).get('MAE', 0),
                    product_level_mape=product_result.get('error_metrics', {}).get('MAPE', 0),
                    shop_metrics=[],
                    percentage_mae=0,
                    percentage_mse=0,
                    distribution_accuracy=0,
                    has_product_forecast=True,
                    has_percentage_forecast=False,
                    has_error=True,
                    error_message=f"Percentage forecast failed: {percentage_result['error']}"
                )
            
            # Step 3: Combine forecasts to get shop-level predictions
            total_predicted_sales = product_result.get('predicted_sales', 0)
            shop_percentages = percentage_result.get('shop_percentages', [])
            
            # Step 4: Get actual shop-level sales for validation
            actual_shop_sales = self._get_actual_shop_sales(window, goods_name)
            
            # Step 5: Calculate shop-level metrics
            shop_metrics = self._calculate_shop_level_metrics(
                total_predicted_sales, shop_percentages, actual_shop_sales
            )
            
            # Step 6: Calculate distribution-level metrics
            percentage_mae, percentage_mse, distribution_accuracy = self._calculate_distribution_metrics(
                shop_metrics
            )
            
            # Create integrated result
            result = IntegratedBacktestResult(
                window_start=window['test_start'].strftime('%Y-%m-%d'),
                window_end=window['test_end'].strftime('%Y-%m-%d'),
                product_info=product_info,
                total_actual_sales=product_result.get('actual_sales', 0),
                total_predicted_sales=total_predicted_sales,
                product_level_mae=product_result.get('error_metrics', {}).get('MAE', 0),
                product_level_mape=product_result.get('error_metrics', {}).get('MAPE', 0),
                shop_metrics=shop_metrics,
                percentage_mae=percentage_mae,
                percentage_mse=percentage_mse,
                distribution_accuracy=distribution_accuracy,
                has_product_forecast=True,
                has_percentage_forecast=True,
                has_error=False
            )
            
            logger.info(f"Completed integrated forecast for {goods_name} - {len(shop_metrics)} shops")
            return result
            
        except Exception as e:
            logger.error(f"Error in integrated forecast for {goods_name}: {str(e)}")
            return IntegratedBacktestResult(
                window_start=window['test_start'].strftime('%Y-%m-%d'),
                window_end=window['test_end'].strftime('%Y-%m-%d'),
                product_info=product_info,
                total_actual_sales=0,
                total_predicted_sales=0,
                product_level_mae=0,
                product_level_mape=0,
                shop_metrics=[],
                percentage_mae=0,
                percentage_mse=0,
                distribution_accuracy=0,
                has_product_forecast=False,
                has_percentage_forecast=False,
                has_error=True,
                error_message=str(e)
            )
    
    def _get_actual_shop_sales(self, window: Dict[str, Any], goods_name: str) -> Dict[str, float]:
        """
        Get actual shop-level sales for the test window.
        
        Args:
            window (Dict[str, Any]): Test window definition
            goods_name (str): Product name
            
        Returns:
            Dict[str, float]: Mapping of shop_code to actual sales
        """
        # Filter data for test period and product
        test_data = self.full_data[
            (self.full_data['dt'] >= window['test_start']) &
            (self.full_data['dt'] <= window['test_end']) &
            (self.full_data['goods_name'] == goods_name)
        ]
        
        if test_data.empty:
            logger.warning(f"No actual sales data found for {goods_name} in test window")
            return {}
        
        # Group by shop and sum sales
        shop_sales = test_data.groupby('shop_code')['sale_qty'].sum().to_dict()
        
        # Convert shop codes to strings for consistency
        return {str(shop_code): sales for shop_code, sales in shop_sales.items()}
    
    def _calculate_shop_level_metrics(self, total_predicted_sales: float, 
                                    shop_percentages: List[Dict], 
                                    actual_shop_sales: Dict[str, float]) -> List[ShopLevelMetrics]:
        """
        Calculate metrics for each shop.
        
        Args:
            total_predicted_sales (float): Total predicted sales for product
            shop_percentages (List[Dict]): Predicted shop percentages
            actual_shop_sales (Dict[str, float]): Actual shop sales
            
        Returns:
            List[ShopLevelMetrics]: Metrics for each shop
        """
        shop_metrics = []
        total_actual_sales = sum(actual_shop_sales.values())
        
        for shop_data in shop_percentages:
            shop_code = str(shop_data.get('shop_code', ''))
            shop_name = str(shop_data.get('shop_name', ''))
            predicted_percentage = float(shop_data.get('predicted_percentage', 0))
            
            # Calculate predicted sales for this shop
            predicted_sales = (predicted_percentage / 100.0) * total_predicted_sales
            
            # Get actual sales for this shop
            actual_sales = actual_shop_sales.get(shop_code, 0)
            
            # Calculate actual percentage
            actual_percentage = (actual_sales / total_actual_sales * 100) if total_actual_sales > 0 else 0
            
            # Calculate metrics
            mae = abs(actual_sales - predicted_sales)
            mse = (actual_sales - predicted_sales) ** 2
            mape = abs((actual_sales - predicted_sales) / actual_sales * 100) if actual_sales > 0 else float('inf')
            percentage_error = abs(actual_percentage - predicted_percentage)
            
            shop_metrics.append(ShopLevelMetrics(
                shop_code=shop_code,
                shop_name=shop_name,
                actual_sales=actual_sales,
                predicted_sales=predicted_sales,
                predicted_percentage=predicted_percentage,
                actual_percentage=actual_percentage,
                mae=mae,
                mse=mse,
                mape=mape,
                percentage_error=percentage_error
            ))
        
        return shop_metrics
    
    def _calculate_distribution_metrics(self, shop_metrics: List[ShopLevelMetrics]) -> Tuple[float, float, float]:
        """
        Calculate distribution-level metrics.
        
        Args:
            shop_metrics (List[ShopLevelMetrics]): Shop-level metrics
            
        Returns:
            Tuple[float, float, float]: percentage_mae, percentage_mse, distribution_accuracy
        """
        if not shop_metrics:
            return 0.0, 0.0, 0.0
        
        # Calculate percentage prediction errors
        percentage_errors = [metric.percentage_error for metric in shop_metrics]
        percentage_mae = np.mean(percentage_errors)
        percentage_mse = np.mean([error ** 2 for error in percentage_errors])
        
        # Calculate distribution accuracy (1 - normalized total percentage error)
        total_percentage_error = sum(percentage_errors)
        max_possible_error = 200.0  # Maximum error when all predictions are completely wrong
        distribution_accuracy = max(0, 1 - (total_percentage_error / max_possible_error)) * 100
        
        return float(percentage_mae), float(percentage_mse), float(distribution_accuracy)
    
    def run_integrated_backtest(self, products: List[Dict[str, Any]]) -> List[IntegratedBacktestResult]:
        """
        Run integrated backtest for multiple products.
        
        Args:
            products (List[Dict[str, Any]]): List of product information
            
        Returns:
            List[IntegratedBacktestResult]: Complete backtest results
        """
        all_results = []
        
        # Collect all windows from all products
        all_windows = []
        for product in products:
            logger.info(f"Creating windows for product: {product['goods_name']}")
            windows = self.create_integrated_test_windows(product)
            
            # Limit windows if max_windows is specified
            if self.max_windows is not None and len(windows) > self.max_windows:
                windows = windows[:self.max_windows]
                logger.info(f"Limited to {self.max_windows} windows for demo purposes")
            
            all_windows.extend(windows)
        
        if not all_windows:
            logger.warning("No valid windows generated for any product")
            return []
        
        logger.info(f"Starting integrated backtest for {len(all_windows)} windows using {self.max_workers} workers")
        
        # Process windows in parallel
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # Submit all tasks
            future_to_window = {
                executor.submit(self.run_integrated_forecast_for_window, window): window 
                for window in all_windows
            }
            
            # Collect results
            completed_count = 0
            for future in as_completed(future_to_window):
                window = future_to_window[future]
                try:
                    result = future.result()
                    
                    # Thread-safe access to shared state
                    with self._lock:
                        all_results.append(result)
                    
                    completed_count += 1
                    if completed_count % 5 == 0:  # Log progress every 5 completions
                        logger.info(f"Completed {completed_count}/{len(all_windows)} windows")
                        
                except Exception as e:
                    logger.error(f"Window execution failed for {window['product_info']['goods_name']}: {str(e)}")
        
        self.results = all_results
        logger.info(f"Integrated backtest completed with {len(all_results)} results")
        return all_results
    
    def generate_comprehensive_report(self) -> Dict[str, Any]:
        """
        Generate comprehensive report with multi-level analysis.
        
        Returns:
            Dict[str, Any]: Complete analysis report
        """
        if not self.results:
            return {"error": "No results available for analysis"}
        
        # Filter successful results
        successful_results = [r for r in self.results if not r.has_error]
        
        if not successful_results:
            return {"error": "No successful results available for analysis"}
        
        # Product-level analysis
        product_analysis = self._analyze_product_level_performance(successful_results)
        
        # Shop-level analysis
        shop_analysis = self._analyze_shop_level_performance(successful_results)
        
        # Distribution analysis
        distribution_analysis = self._analyze_distribution_performance(successful_results)
        
        # Overall summary
        overall_summary = {
            "total_windows_tested": len(self.results),
            "successful_windows": len(successful_results),
            "failed_windows": len(self.results) - len(successful_results),
            "success_rate": len(successful_results) / len(self.results) * 100,
            "total_products": len(set(r.product_info['goods_name'] for r in self.results)),
            "total_shops_analyzed": len(set(shop.shop_code for r in successful_results for shop in r.shop_metrics))
        }
        
        return {
            "overall_summary": overall_summary,
            "product_level_analysis": product_analysis,
            "shop_level_analysis": shop_analysis,
            "distribution_analysis": distribution_analysis,
            "detailed_results": [self._result_to_dict(r) for r in successful_results]
        }
    
    def _analyze_product_level_performance(self, results: List[IntegratedBacktestResult]) -> Dict[str, Any]:
        """Analyze product-level forecasting performance."""
        product_maes = [r.product_level_mae for r in results if r.has_product_forecast]
        product_mapes = [r.product_level_mape for r in results if r.has_product_forecast and not np.isinf(r.product_level_mape)]
        
        return {
            "average_mae": np.mean(product_maes) if product_maes else 0,
            "median_mae": np.median(product_maes) if product_maes else 0,
            "average_mape": np.mean(product_mapes) if product_mapes else 0,
            "median_mape": np.median(product_mapes) if product_mapes else 0,
            "total_forecasts": len(product_maes)
        }
    
    def _analyze_shop_level_performance(self, results: List[IntegratedBacktestResult]) -> Dict[str, Any]:
        """Analyze shop-level forecasting performance."""
        all_shop_metrics = []
        for result in results:
            all_shop_metrics.extend(result.shop_metrics)
        
        if not all_shop_metrics:
            return {"error": "No shop-level metrics available"}
        
        # Overall shop metrics
        shop_maes = [m.mae for m in all_shop_metrics]
        shop_mapes = [m.mape for m in all_shop_metrics if not np.isinf(m.mape)]
        
        # Per-shop analysis
        shop_performance = defaultdict(list)
        for metric in all_shop_metrics:
            shop_performance[metric.shop_code].append(metric)
        
        shop_summary = {}
        for shop_code, metrics in shop_performance.items():
            shop_name = metrics[0].shop_name
            shop_maes = [m.mae for m in metrics]
            shop_mapes = [m.mape for m in metrics if not np.isinf(m.mape)]
            
            shop_summary[shop_code] = {
                "shop_name": shop_name,
                "forecast_count": len(metrics),
                "average_mae": np.mean(shop_maes),
                "average_mape": np.mean(shop_mapes) if shop_mapes else float('inf'),
                "total_actual_sales": sum(m.actual_sales for m in metrics),
                "total_predicted_sales": sum(m.predicted_sales for m in metrics)
            }
        
        return {
            "overall_shop_mae": np.mean(shop_maes),
            "overall_shop_mape": np.mean(shop_mapes) if shop_mapes else float('inf'),
            "total_shop_forecasts": len(all_shop_metrics),
            "unique_shops": len(shop_performance),
            "per_shop_performance": shop_summary
        }
    
    def _analyze_distribution_performance(self, results: List[IntegratedBacktestResult]) -> Dict[str, Any]:
        """Analyze distribution forecasting performance."""
        percentage_maes = [r.percentage_mae for r in results if r.has_percentage_forecast]
        distribution_accuracies = [r.distribution_accuracy for r in results if r.has_percentage_forecast]
        
        return {
            "average_percentage_mae": np.mean(percentage_maes) if percentage_maes else 0,
            "median_percentage_mae": np.median(percentage_maes) if percentage_maes else 0,
            "average_distribution_accuracy": np.mean(distribution_accuracies) if distribution_accuracies else 0,
            "median_distribution_accuracy": np.median(distribution_accuracies) if distribution_accuracies else 0,
            "total_distribution_forecasts": len(percentage_maes)
        }
    
    def _result_to_dict(self, result: IntegratedBacktestResult) -> Dict[str, Any]:
        """Convert result object to dictionary for JSON serialization."""
        return {
            "window_start": result.window_start,
            "window_end": result.window_end,
            "product_info": result.product_info,
            "total_actual_sales": result.total_actual_sales,
            "total_predicted_sales": result.total_predicted_sales,
            "product_level_mae": result.product_level_mae,
            "product_level_mape": result.product_level_mape,
            "shop_metrics": [
                {
                    "shop_code": m.shop_code,
                    "shop_name": m.shop_name,
                    "actual_sales": m.actual_sales,
                    "predicted_sales": m.predicted_sales,
                    "predicted_percentage": m.predicted_percentage,
                    "actual_percentage": m.actual_percentage,
                    "mae": m.mae,
                    "mse": m.mse,
                    "mape": m.mape,
                    "percentage_error": m.percentage_error
                }
                for m in result.shop_metrics
            ],
            "percentage_mae": result.percentage_mae,
            "percentage_mse": result.percentage_mse,
            "distribution_accuracy": result.distribution_accuracy,
            "has_product_forecast": result.has_product_forecast,
            "has_percentage_forecast": result.has_percentage_forecast,
            "has_error": result.has_error,
            "error_message": result.error_message
        }
    
    def _find_chinese_font(self) -> str:
        """Find the best available Chinese font for plotting."""
        font_list = [f.name for f in fm.fontManager.ttflist]
        
        chinese_fonts = [
            'Noto Sans CJK SC',
            'Noto Sans CJK TC', 
            'WenQuanYi Micro Hei',
            'WenQuanYi Zen Hei',
            'SimHei',
            'Microsoft YaHei',
            'Arial Unicode MS'
        ]
        
        for font in chinese_fonts:
            if font in font_list:
                return font
        
        return 'DejaVu Sans'
    
    def create_actual_vs_predicted_plot(self) -> Optional[str]:
        """
        Create actual vs predicted sales scatter plot.
        
        Returns:
            Optional[str]: Path to saved plot file, None if no data
        """
        if not self.results:
            logger.warning("No results available for plotting")
            return None
        
        # Filter successful results with valid data
        successful_results = [r for r in self.results if not r.has_error and r.shop_metrics]
        
        if not successful_results:
            logger.warning("No successful results with shop metrics for plotting")
            return None
            
        # Collect all actual vs predicted data points at shop level
        actual_sales = []
        predicted_sales = []
        
        for result in successful_results:
            for shop_metric in result.shop_metrics:
                if shop_metric.actual_sales > 0:  # Only include shops with actual sales
                    actual_sales.append(shop_metric.actual_sales)
                    predicted_sales.append(shop_metric.predicted_sales)
        
        if len(actual_sales) < 2:
            logger.warning("Insufficient data points for plotting")
            return None
        
        # Set up Chinese font
        chinese_font = self._find_chinese_font()
        plt.rcParams.update({
            'font.sans-serif': [chinese_font, 'DejaVu Sans', 'Arial'],
            'axes.unicode_minus': False,
            'font.size': 12
        })
        
        # Create the plot
        fig, ax = plt.subplots(figsize=(10, 8))
        
        # Create scatter plot
        scatter = ax.scatter(actual_sales, predicted_sales, 
                           alpha=0.6, color='blue', s=50, 
                           edgecolors='darkblue', linewidth=0.5,
                           label=f'数据点 (n={len(actual_sales)})')
        
        # Add perfect prediction line (y=x)
        min_val = min(min(actual_sales), min(predicted_sales))
        max_val = max(max(actual_sales), max(predicted_sales))
        ax.plot([min_val, max_val], [min_val, max_val], 
                'r--', linewidth=2, alpha=0.8, label='完美预测线')
        
        # Set labels and title
        ax.set_xlabel('实际销量', fontsize=14, fontweight='bold', fontname=chinese_font)
        ax.set_ylabel('预测销量', fontsize=14, fontweight='bold', fontname=chinese_font)
        ax.set_title('店铺级别实际 vs 预测销量散点图', 
                    fontsize=16, fontweight='bold', pad=20, fontname=chinese_font)
        
        # Add grid
        ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.8)
        
        # Add legend
        legend = ax.legend(loc='upper left', fontsize=12, framealpha=0.9)
        for text in legend.get_texts():
            text.set_fontname(chinese_font)
        
        # Calculate and display metrics
        actual_array = np.array(actual_sales)
        predicted_array = np.array(predicted_sales)
        
        mae = np.mean(np.abs(actual_array - predicted_array))
        mse = np.mean((actual_array - predicted_array) ** 2)
        
        # Calculate R-squared
        ss_res = np.sum((actual_array - predicted_array) ** 2)
        ss_tot = np.sum((actual_array - np.mean(actual_array)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        # Calculate MAPE for non-zero actual values
        non_zero_mask = actual_array > 0
        if np.any(non_zero_mask):
            mape = np.mean(np.abs((actual_array[non_zero_mask] - predicted_array[non_zero_mask]) / actual_array[non_zero_mask])) * 100
        else:
            mape = float('inf')
        
        # Add statistics box
        stats_text = f"""预测性能指标:
MAE: {mae:.2f}
MSE: {mse:.2f}
R²: {r_squared:.3f}
MAPE: {mape:.1f}%"""
        
        ax.text(0.05, 0.95, stats_text, transform=ax.transAxes, 
                fontsize=11, verticalalignment='top', fontname=chinese_font,
                bbox=dict(boxstyle='round,pad=0.5', facecolor='lightblue', alpha=0.8))
        
        # Adjust layout
        plt.tight_layout()
        
        # Create plots directory
        plots_dir = self.output_dir / "plots"
        plots_dir.mkdir(exist_ok=True)
        
        # Save the plot
        plot_path = plots_dir / "actual_vs_predicted.png"
        plt.savefig(plot_path, dpi=300, bbox_inches='tight', 
                   facecolor='white', edgecolor='none', format='png')
        plt.close()
        
        logger.info(f"Actual vs predicted plot saved to {plot_path}")
        return str(plot_path)
    
    def save_results(self, filename: Optional[str] = None) -> str:
        """
        Save comprehensive results to JSON file and generate plots.
        
        Args:
            filename (Optional[str]): Output filename
            
        Returns:
            str: Path to saved file
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"integrated_backtest_results_{timestamp}.json"
        
        output_path = self.output_dir / filename
        
        # Generate comprehensive report
        report = self.generate_comprehensive_report()
        
        # Save to file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        # Generate actual vs predicted plot
        plot_path = self.create_actual_vs_predicted_plot()
        if plot_path:
            logger.info(f"Plot generated: {plot_path}")
        
        logger.info(f"Integrated backtest results saved to {output_path}")
        return str(output_path)

def main():
    """Main function for command-line usage."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Integrated Shop-Level Forecasting Backtest')
    parser.add_argument('--data', type=str, required=True, help='Path to CSV data file')
    parser.add_argument('--products-json', type=str, required=True, help='Path to products JSON file')
    parser.add_argument('--lookback', type=int, default=365, help='Lookback period in days')
    parser.add_argument('--window', type=int, default=14, help='Test window size in days')
    parser.add_argument('--workers', type=int, default=3, help='Number of parallel workers')
    parser.add_argument('--output', type=str, help='Output directory')
    
    args = parser.parse_args()
    
    # Load products
    with open(args.products_json, 'r', encoding='utf-8') as f:
        products = json.load(f)
    
    logger.info(f"Loaded {len(products)} products for integrated backtest")
    
    # Initialize backtester
    output_dir = Path(args.output) if args.output else None
    backtester = IntegratedShopBacktester(
        data_path=args.data,
        lookback_period=args.lookback,
        test_window_days=args.window,
        max_workers=args.workers,
        output_dir=output_dir
    )
    
    # Run backtest
    logger.info("Starting integrated backtest...")
    results = backtester.run_integrated_backtest(products)
    
    # Save results
    output_path = backtester.save_results()
    
    # Print summary
    report = backtester.generate_comprehensive_report()
    
    if "error" not in report:
        print("\n=== Integrated Backtest Summary ===")
        summary = report["overall_summary"]
        print(f"Total Windows: {summary['total_windows_tested']}")
        print(f"Successful: {summary['successful_windows']} ({summary['success_rate']:.1f}%)")
        print(f"Products: {summary['total_products']}")
        print(f"Shops: {summary['total_shops_analyzed']}")
        
        if "product_level_analysis" in report:
            prod_analysis = report["product_level_analysis"]
            print(f"\nProduct-Level Performance:")
            print(f"  Average MAE: {prod_analysis.get('average_mae', 0):.2f}")
            print(f"  Average MAPE: {prod_analysis.get('average_mape', 0):.2f}%")
        
        if "shop_level_analysis" in report:
            shop_analysis = report["shop_level_analysis"]
            print(f"\nShop-Level Performance:")
            print(f"  Average MAE: {shop_analysis.get('overall_shop_mae', 0):.2f}")
            print(f"  Average MAPE: {shop_analysis.get('overall_shop_mape', 0):.2f}%")
        
        if "distribution_analysis" in report:
            dist_analysis = report["distribution_analysis"]
            print(f"\nDistribution Performance:")
            print(f"  Average Percentage MAE: {dist_analysis.get('average_percentage_mae', 0):.2f}%")
            print(f"  Average Distribution Accuracy: {dist_analysis.get('average_distribution_accuracy', 0):.2f}%")
    
    print(f"\nResults saved to: {output_path}")

if __name__ == "__main__":
    main()