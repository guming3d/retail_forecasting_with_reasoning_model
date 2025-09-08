#!/usr/bin/env python3
"""
Integrated Backtest Reporter

This module provides comprehensive reporting and visualization capabilities
for the integrated shop-level forecasting backtest results.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import seaborn as sns
from pathlib import Path
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class IntegratedBacktestReporter:
    """
    Comprehensive reporting system for integrated backtest results.
    """
    
    def __init__(self, results_file: str):
        """
        Initialize reporter with results file.
        
        Args:
            results_file (str): Path to JSON results file
        """
        self.results_file = Path(results_file)
        self.results_data = None
        self.output_dir = self.results_file.parent / "reports"
        self.output_dir.mkdir(exist_ok=True)
        
        # Configure Chinese font support
        self._configure_fonts()
        
        # Load results
        self._load_results()
    
    def _configure_fonts(self):
        """Configure matplotlib for Chinese character support."""
        # Find the best available Chinese font
        chinese_font = self._find_chinese_font()
        
        # Configure matplotlib with robust font settings
        plt.rcParams.update({
            'font.sans-serif': [chinese_font, 'DejaVu Sans', 'Arial'],
            'axes.unicode_minus': False,
            'font.size': 10
        })
        
        logger.info(f"Configured Chinese font: {chinese_font}")
    
    def _find_chinese_font(self):
        """Find the best available Chinese font."""
        # Get all available fonts
        font_list = [f.name for f in fm.fontManager.ttflist]
        
        # Preferred Chinese fonts in order of preference
        chinese_fonts = [
            'Noto Sans CJK SC',
            'Noto Sans CJK TC', 
            'WenQuanYi Micro Hei',
            'WenQuanYi Zen Hei',
            'SimHei',
            'Microsoft YaHei',
            'Arial Unicode MS'
        ]
        
        # Find the first available Chinese font
        for font in chinese_fonts:
            if font in font_list:
                return font
        
        # If no Chinese font found, use Unicode fallback
        logger.warning("No Chinese font found, using DejaVu Sans with Unicode support")
        return 'DejaVu Sans'
    
    def _load_results(self):
        """Load results from JSON file."""
        try:
            with open(self.results_file, 'r', encoding='utf-8') as f:
                self.results_data = json.load(f)
            logger.info(f"Loaded results from {self.results_file}")
        except Exception as e:
            logger.error(f"Error loading results: {e}")
            raise
    
    def generate_executive_summary(self) -> str:
        """
        Generate executive summary report.
        
        Returns:
            str: Path to generated summary file
        """
        if not self.results_data or "error" in self.results_data:
            logger.error("No valid results data available")
            return ""
        
        summary = self.results_data.get("overall_summary", {})
        product_analysis = self.results_data.get("product_level_analysis", {})
        shop_analysis = self.results_data.get("shop_level_analysis", {})
        distribution_analysis = self.results_data.get("distribution_analysis", {})
        
        # Create markdown report
        report_lines = [
            "# 集成店铺级预测回测分析报告",
            f"*生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
            "",
            "## 执行摘要",
            "",
            f"本次回测分析了**{summary.get('total_products', 0)}个商品**在**{summary.get('total_shops_analyzed', 0)}家门店**的销售预测准确性。",
            f"共测试了{summary.get('total_windows_tested', 0)}个时间窗口，成功率为**{summary.get('success_rate', 0):.1f}%**。",
            "",
            "### 核心发现",
            "",
            f"- **产品级预测准确性**: 平均绝对误差(MAE) {product_analysis.get('average_mae', 0):.2f}，平均绝对百分比误差(MAPE) {product_analysis.get('average_mape', 0):.2f}%",
            f"- **店铺级预测准确性**: 平均绝对误差(MAE) {shop_analysis.get('overall_shop_mae', 0):.2f}，平均绝对百分比误差(MAPE) {shop_analysis.get('overall_shop_mape', 0):.2f}%",
            f"- **分布预测准确性**: 百分比平均绝对误差 {distribution_analysis.get('average_percentage_mae', 0):.2f}%，分布准确度 {distribution_analysis.get('average_distribution_accuracy', 0):.2f}%",
            "",
            "## 详细分析",
            "",
            "### 1. 产品级别预测表现",
            "",
            f"- 总预测次数: {product_analysis.get('total_forecasts', 0)}",
            f"- 平均绝对误差: {product_analysis.get('average_mae', 0):.2f} 件",
            f"- 中位数绝对误差: {product_analysis.get('median_mae', 0):.2f} 件",
            f"- 平均绝对百分比误差: {product_analysis.get('average_mape', 0):.2f}%",
            f"- 中位数绝对百分比误差: {product_analysis.get('median_mape', 0):.2f}%",
            "",
            "### 2. 店铺级别预测表现",
            "",
            f"- 总店铺预测次数: {shop_analysis.get('total_shop_forecasts', 0)}",
            f"- 涉及独立店铺数: {shop_analysis.get('unique_shops', 0)}",
            f"- 整体店铺MAE: {shop_analysis.get('overall_shop_mae', 0):.2f} 件",
            f"- 整体店铺MAPE: {shop_analysis.get('overall_shop_mape', 0):.2f}%",
            "",
            "### 3. 分布预测表现",
            "",
            f"- 总分布预测次数: {distribution_analysis.get('total_distribution_forecasts', 0)}",
            f"- 平均百分比MAE: {distribution_analysis.get('average_percentage_mae', 0):.2f}%",
            f"- 中位数百分比MAE: {distribution_analysis.get('median_percentage_mae', 0):.2f}%",
            f"- 平均分布准确度: {distribution_analysis.get('average_distribution_accuracy', 0):.2f}%",
            f"- 中位数分布准确度: {distribution_analysis.get('median_distribution_accuracy', 0):.2f}%",
            "",
        ]
        
        # Add top performing shops if available
        per_shop_performance = shop_analysis.get('per_shop_performance', {})
        if per_shop_performance:
            report_lines.extend([
                "### 4. 店铺表现排名 (按MAE排序)",
                "",
                "| 店铺代码 | 店铺名称 | 预测次数 | 平均MAE | 平均MAPE | 实际总销量 | 预测总销量 |",
                "|---------|---------|---------|---------|---------|----------|----------|"
            ])
            
            # Sort shops by MAE
            sorted_shops = sorted(per_shop_performance.items(), 
                                key=lambda x: x[1]['average_mae'])
            
            for shop_code, metrics in sorted_shops[:10]:  # Top 10 shops
                shop_name = metrics['shop_name']
                forecast_count = metrics['forecast_count']
                avg_mae = metrics['average_mae']
                avg_mape = metrics['average_mape']
                total_actual = metrics['total_actual_sales']
                total_predicted = metrics['total_predicted_sales']
                
                report_lines.append(
                    f"| {shop_code} | {shop_name} | {forecast_count} | {avg_mae:.2f} | "
                    f"{avg_mape:.2f}% | {total_actual:.0f} | {total_predicted:.0f} |"
                )
            
            report_lines.extend(["", ""])
        
        report_lines.extend([
            "## 结论与建议",
            "",
            "### 模型优势",
            "1. 成功整合了产品级总量预测和店铺级分布预测",
            "2. 提供了多层次的预测验证机制",
            "3. 能够识别不同店铺的预测准确性差异",
            "",
            "### 改进方向",
            "1. 针对预测误差较大的店铺进行专门优化",
            "2. 考虑引入更多店铺特征(位置、面积、客流等)",
            "3. 优化分布预测算法以提高百分比预测准确性",
            "",
            "### 业务应用建议",
            "1. 对于高准确性店铺，可直接应用预测结果进行库存规划",
            "2. 对于预测误差较大的店铺，建议结合人工判断调整预测结果",
            "3. 定期更新模型参数以适应市场变化",
            "",
            "---",
            f"*报告生成于: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*"
        ])
        
        # Save report
        report_path = self.output_dir / "executive_summary.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
        
        logger.info(f"Executive summary saved to {report_path}")
        return str(report_path)
    
    def create_performance_visualizations(self) -> List[str]:
        """
        Create comprehensive performance visualizations.
        
        Returns:
            List[str]: List of paths to generated plots
        """
        if not self.results_data or "error" in self.results_data:
            logger.error("No valid results data available")
            return []
        
        plot_paths = []
        
        # Extract data for plotting
        detailed_results = self.results_data.get("detailed_results", [])
        if not detailed_results:
            logger.warning("No detailed results available for visualization")
            return []
        
        # 1. Product-level performance comparison
        plot_paths.append(self._create_product_performance_plot(detailed_results))
        
        # 2. Shop-level error distribution
        plot_paths.append(self._create_shop_error_distribution_plot(detailed_results))
        
        # 3. Distribution accuracy analysis
        plot_paths.append(self._create_distribution_accuracy_plot(detailed_results))
        
        # 4. Time series performance
        plot_paths.append(self._create_time_series_performance_plot(detailed_results))
        
        # 5. Shop performance heatmap
        plot_paths.append(self._create_shop_performance_heatmap(detailed_results))
        
        return [p for p in plot_paths if p]  # Filter out None values
    
    def _create_product_performance_plot(self, detailed_results: List[Dict]) -> Optional[str]:
        """Create product-level performance comparison plot."""
        try:
            # Extract product-level metrics
            products = []
            actual_sales = []
            predicted_sales = []
            maes = []
            mapes = []
            
            for result in detailed_results:
                if not result.get('has_error', True):
                    products.append(result['product_info']['goods_name'][:20] + '...')
                    actual_sales.append(result['total_actual_sales'])
                    predicted_sales.append(result['total_predicted_sales'])
                    maes.append(result['product_level_mae'])
                    if not np.isinf(result['product_level_mape']):
                        mapes.append(result['product_level_mape'])
                    else:
                        mapes.append(0)
            
            if not products:
                return None
            
            # Create subplot figure
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
            fig.suptitle('产品级预测性能分析', fontsize=16, fontweight='bold')
            
            # 1. Actual vs Predicted scatter plot
            ax1.scatter(actual_sales, predicted_sales, alpha=0.6, color='blue')
            ax1.plot([0, max(max(actual_sales), max(predicted_sales))], 
                    [0, max(max(actual_sales), max(predicted_sales))], 
                    'r--', label='完美预测线')
            ax1.set_xlabel('实际销量')
            ax1.set_ylabel('预测销量')
            ax1.set_title('实际 vs 预测销量散点图')
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # 2. MAE distribution
            ax2.hist(maes, bins=20, alpha=0.7, color='green', edgecolor='black')
            ax2.set_xlabel('平均绝对误差 (MAE)')
            ax2.set_ylabel('频数')
            ax2.set_title('MAE分布直方图')
            ax2.axvline(np.mean(maes), color='red', linestyle='--', label=f'平均MAE: {np.mean(maes):.2f}')
            ax2.legend()
            ax2.grid(True, alpha=0.3)
            
            # 3. MAPE distribution
            valid_mapes = [m for m in mapes if m < 500]  # Filter extreme outliers
            if valid_mapes:
                ax3.hist(valid_mapes, bins=20, alpha=0.7, color='orange', edgecolor='black')
                ax3.set_xlabel('平均绝对百分比误差 (MAPE) %')
                ax3.set_ylabel('频数')
                ax3.set_title('MAPE分布直方图')
                ax3.axvline(np.mean(valid_mapes), color='red', linestyle='--', 
                           label=f'平均MAPE: {np.mean(valid_mapes):.2f}%')
                ax3.legend()
                ax3.grid(True, alpha=0.3)
            
            # 4. Product ranking by performance (top 10)
            if len(products) >= 10:
                # Sort by MAE
                sorted_indices = np.argsort(maes)[:10]
                top_products = [products[i] for i in sorted_indices]
                top_maes = [maes[i] for i in sorted_indices]
                
                ax4.barh(range(len(top_products)), top_maes, color='lightcoral')
                ax4.set_yticks(range(len(top_products)))
                ax4.set_yticklabels(top_products, fontsize=8)
                ax4.set_xlabel('MAE')
                ax4.set_title('表现最佳的10个商品 (按MAE排序)')
                ax4.grid(True, alpha=0.3)
            
            plt.tight_layout()
            plot_path = self.output_dir / "product_performance_analysis.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"Product performance plot saved to {plot_path}")
            return str(plot_path)
            
        except Exception as e:
            logger.error(f"Error creating product performance plot: {e}")
            return None
    
    def _create_shop_error_distribution_plot(self, detailed_results: List[Dict]) -> Optional[str]:
        """Create shop-level error distribution analysis."""
        try:
            # Collect all shop metrics
            all_shop_metrics = []
            for result in detailed_results:
                if not result.get('has_error', True):
                    all_shop_metrics.extend(result.get('shop_metrics', []))
            
            if not all_shop_metrics:
                return None
            
            # Extract metrics
            shop_maes = [m['mae'] for m in all_shop_metrics]
            shop_mapes = [m['mape'] for m in all_shop_metrics if not np.isinf(m['mape'])]
            percentage_errors = [m['percentage_error'] for m in all_shop_metrics]
            
            # Create visualization
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
            fig.suptitle('店铺级预测误差分析', fontsize=16, fontweight='bold')
            
            # 1. Shop MAE distribution
            ax1.hist(shop_maes, bins=30, alpha=0.7, color='blue', edgecolor='black')
            ax1.set_xlabel('店铺MAE')
            ax1.set_ylabel('频数')
            ax1.set_title('店铺MAE分布')
            ax1.axvline(np.mean(shop_maes), color='red', linestyle='--', 
                       label=f'平均MAE: {np.mean(shop_maes):.2f}')
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # 2. Shop MAPE distribution (filtered)
            filtered_mapes = [m for m in shop_mapes if m < 500]
            if filtered_mapes:
                ax2.hist(filtered_mapes, bins=30, alpha=0.7, color='green', edgecolor='black')
                ax2.set_xlabel('店铺MAPE (%)')
                ax2.set_ylabel('频数')
                ax2.set_title('店铺MAPE分布')
                ax2.axvline(np.mean(filtered_mapes), color='red', linestyle='--',
                           label=f'平均MAPE: {np.mean(filtered_mapes):.2f}%')
                ax2.legend()
                ax2.grid(True, alpha=0.3)
            
            # 3. Percentage error distribution
            ax3.hist(percentage_errors, bins=30, alpha=0.7, color='orange', edgecolor='black')
            ax3.set_xlabel('百分比预测误差 (%)')
            ax3.set_ylabel('频数')
            ax3.set_title('百分比预测误差分布')
            ax3.axvline(np.mean(percentage_errors), color='red', linestyle='--',
                       label=f'平均误差: {np.mean(percentage_errors):.2f}%')
            ax3.legend()
            ax3.grid(True, alpha=0.3)
            
            # 4. Error correlation analysis
            if len(shop_maes) == len(percentage_errors):
                ax4.scatter(shop_maes, percentage_errors, alpha=0.6, color='purple')
                ax4.set_xlabel('店铺MAE')
                ax4.set_ylabel('百分比预测误差 (%)')
                ax4.set_title('MAE vs 百分比误差散点图')
                
                # Add correlation coefficient
                correlation = np.corrcoef(shop_maes, percentage_errors)[0, 1]
                ax4.text(0.05, 0.95, f'相关系数: {correlation:.3f}', 
                        transform=ax4.transAxes, fontsize=10,
                        bbox=dict(boxstyle="round", facecolor='wheat', alpha=0.5))
                ax4.grid(True, alpha=0.3)
            
            plt.tight_layout()
            plot_path = self.output_dir / "shop_error_distribution.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"Shop error distribution plot saved to {plot_path}")
            return str(plot_path)
            
        except Exception as e:
            logger.error(f"Error creating shop error distribution plot: {e}")
            return None
    
    def _create_distribution_accuracy_plot(self, detailed_results: List[Dict]) -> Optional[str]:
        """Create distribution accuracy analysis plot."""
        try:
            # Extract distribution metrics
            distribution_accuracies = []
            percentage_maes = []
            num_shops_per_forecast = []
            
            for result in detailed_results:
                if not result.get('has_error', True) and result.get('has_percentage_forecast', False):
                    distribution_accuracies.append(result['distribution_accuracy'])
                    percentage_maes.append(result['percentage_mae'])
                    num_shops_per_forecast.append(len(result.get('shop_metrics', [])))
            
            if not distribution_accuracies:
                return None
            
            # Create visualization
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
            fig.suptitle('分布预测准确性分析', fontsize=16, fontweight='bold')
            
            # 1. Distribution accuracy histogram
            ax1.hist(distribution_accuracies, bins=20, alpha=0.7, color='blue', edgecolor='black')
            ax1.set_xlabel('分布准确度 (%)')
            ax1.set_ylabel('频数')
            ax1.set_title('分布准确度分布')
            ax1.axvline(np.mean(distribution_accuracies), color='red', linestyle='--',
                       label=f'平均准确度: {np.mean(distribution_accuracies):.2f}%')
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # 2. Percentage MAE histogram
            ax2.hist(percentage_maes, bins=20, alpha=0.7, color='green', edgecolor='black')
            ax2.set_xlabel('百分比MAE (%)')
            ax2.set_ylabel('频数')
            ax2.set_title('百分比MAE分布')
            ax2.axvline(np.mean(percentage_maes), color='red', linestyle='--',
                       label=f'平均MAE: {np.mean(percentage_maes):.2f}%')
            ax2.legend()
            ax2.grid(True, alpha=0.3)
            
            # 3. Accuracy vs Number of shops
            ax3.scatter(num_shops_per_forecast, distribution_accuracies, alpha=0.6, color='orange')
            ax3.set_xlabel('预测店铺数量')
            ax3.set_ylabel('分布准确度 (%)')
            ax3.set_title('店铺数量 vs 分布准确度')
            ax3.grid(True, alpha=0.3)
            
            # Add trend line
            if len(num_shops_per_forecast) > 1:
                z = np.polyfit(num_shops_per_forecast, distribution_accuracies, 1)
                p = np.poly1d(z)
                ax3.plot(sorted(num_shops_per_forecast), p(sorted(num_shops_per_forecast)), 
                        "r--", alpha=0.8, label='趋势线')
                ax3.legend()
            
            # 4. Accuracy vs MAE correlation
            ax4.scatter(percentage_maes, distribution_accuracies, alpha=0.6, color='purple')
            ax4.set_xlabel('百分比MAE (%)')
            ax4.set_ylabel('分布准确度 (%)')
            ax4.set_title('百分比MAE vs 分布准确度')
            ax4.grid(True, alpha=0.3)
            
            # Add correlation
            if len(percentage_maes) > 1:
                correlation = np.corrcoef(percentage_maes, distribution_accuracies)[0, 1]
                ax4.text(0.05, 0.95, f'相关系数: {correlation:.3f}', 
                        transform=ax4.transAxes, fontsize=10,
                        bbox=dict(boxstyle="round", facecolor='wheat', alpha=0.5))
            
            plt.tight_layout()
            plot_path = self.output_dir / "distribution_accuracy_analysis.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"Distribution accuracy plot saved to {plot_path}")
            return str(plot_path)
            
        except Exception as e:
            logger.error(f"Error creating distribution accuracy plot: {e}")
            return None
    
    def _create_time_series_performance_plot(self, detailed_results: List[Dict]) -> Optional[str]:
        """Create time series performance analysis."""
        try:
            # Extract time series data
            dates = []
            product_maes = []
            shop_avg_maes = []
            
            for result in detailed_results:
                if not result.get('has_error', True):
                    window_start = pd.to_datetime(result['window_start'])
                    dates.append(window_start)
                    product_maes.append(result['product_level_mae'])
                    
                    # Calculate average shop MAE for this window
                    shop_metrics = result.get('shop_metrics', [])
                    if shop_metrics:
                        avg_shop_mae = np.mean([m['mae'] for m in shop_metrics])
                        shop_avg_maes.append(avg_shop_mae)
                    else:
                        shop_avg_maes.append(0)
            
            if not dates:
                return None
            
            # Sort by date
            sorted_data = sorted(zip(dates, product_maes, shop_avg_maes))
            dates, product_maes, shop_avg_maes = zip(*sorted_data)
            
            # Create time series plot
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 10))
            fig.suptitle('时间序列预测性能分析', fontsize=16, fontweight='bold')
            
            # 1. Product-level MAE over time
            ax1.plot(dates, product_maes, marker='o', linewidth=2, markersize=4, color='blue')
            ax1.set_ylabel('产品级MAE')
            ax1.set_title('产品级预测MAE随时间变化')
            ax1.grid(True, alpha=0.3)
            ax1.tick_params(axis='x', rotation=45)
            
            # Add moving average if enough data points
            if len(product_maes) >= 5:
                window_size = min(5, len(product_maes))
                moving_avg = pd.Series(product_maes).rolling(window=window_size, center=True).mean()
                ax1.plot(dates, moving_avg, '--', color='red', alpha=0.7, 
                        label=f'{window_size}期移动平均')
                ax1.legend()
            
            # 2. Shop-level average MAE over time
            ax2.plot(dates, shop_avg_maes, marker='s', linewidth=2, markersize=4, color='green')
            ax2.set_ylabel('店铺平均MAE')
            ax2.set_xlabel('测试窗口开始日期')
            ax2.set_title('店铺级预测平均MAE随时间变化')
            ax2.grid(True, alpha=0.3)
            ax2.tick_params(axis='x', rotation=45)
            
            # Add moving average
            if len(shop_avg_maes) >= 5:
                window_size = min(5, len(shop_avg_maes))
                moving_avg = pd.Series(shop_avg_maes).rolling(window=window_size, center=True).mean()
                ax2.plot(dates, moving_avg, '--', color='red', alpha=0.7, 
                        label=f'{window_size}期移动平均')
                ax2.legend()
            
            plt.tight_layout()
            plot_path = self.output_dir / "time_series_performance.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"Time series performance plot saved to {plot_path}")
            return str(plot_path)
            
        except Exception as e:
            logger.error(f"Error creating time series performance plot: {e}")
            return None
    
    def _create_shop_performance_heatmap(self, detailed_results: List[Dict]) -> Optional[str]:
        """Create shop performance heatmap."""
        try:
            # Collect shop performance data
            shop_performance = {}
            
            for result in detailed_results:
                if not result.get('has_error', True):
                    for shop_metric in result.get('shop_metrics', []):
                        shop_code = shop_metric['shop_code']
                        shop_name = shop_metric['shop_name']
                        
                        if shop_code not in shop_performance:
                            shop_performance[shop_code] = {
                                'shop_name': shop_name,
                                'maes': [],
                                'mapes': [],
                                'percentage_errors': []
                            }
                        
                        shop_performance[shop_code]['maes'].append(shop_metric['mae'])
                        if not np.isinf(shop_metric['mape']):
                            shop_performance[shop_code]['mapes'].append(shop_metric['mape'])
                        shop_performance[shop_code]['percentage_errors'].append(shop_metric['percentage_error'])
            
            if not shop_performance:
                return None
            
            # Create performance matrix (limit to top 20 shops by number of forecasts)
            sorted_shops = sorted(shop_performance.items(), 
                                key=lambda x: len(x[1]['maes']), reverse=True)[:20]
            
            shop_codes = [item[0] for item in sorted_shops]
            shop_names = [item[1]['shop_name'][:15] + '...' for item in sorted_shops]  # Truncate names
            
            # Create metrics matrix
            metrics_data = []
            metric_names = ['平均MAE', '平均MAPE', '平均百分比误差', '预测次数']
            
            for shop_code, data in sorted_shops:
                avg_mae = np.mean(data['maes'])
                avg_mape = np.mean(data['mapes']) if data['mapes'] else 0
                avg_pct_error = np.mean(data['percentage_errors'])
                forecast_count = len(data['maes'])
                
                metrics_data.append([avg_mae, min(avg_mape, 100), avg_pct_error, forecast_count])
            
            metrics_data = np.array(metrics_data)
            
            # Normalize each metric for better visualization
            normalized_data = np.zeros_like(metrics_data)
            for i in range(metrics_data.shape[1]):
                col_data = metrics_data[:, i]
                if col_data.max() > col_data.min():
                    normalized_data[:, i] = (col_data - col_data.min()) / (col_data.max() - col_data.min())
                else:
                    normalized_data[:, i] = 0.5  # If all values are the same
            
            # Create heatmap
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, 10))
            fig.suptitle('店铺预测性能热力图', fontsize=16, fontweight='bold')
            
            # 1. Raw values heatmap
            im1 = ax1.imshow(metrics_data.T, cmap='RdYlBu_r', aspect='auto')
            ax1.set_xticks(range(len(shop_names)))
            ax1.set_xticklabels(shop_names, rotation=45, ha='right', fontsize=8)
            ax1.set_yticks(range(len(metric_names)))
            ax1.set_yticklabels(metric_names)
            ax1.set_title('原始指标值')
            
            # Add text annotations
            for i in range(len(metric_names)):
                for j in range(len(shop_names)):
                    value = metrics_data[j, i]
                    ax1.text(j, i, f'{value:.1f}', ha="center", va="center", 
                            color="white" if value > metrics_data[:, i].mean() else "black",
                            fontsize=6)
            
            # 2. Normalized heatmap
            im2 = ax2.imshow(normalized_data.T, cmap='RdYlBu_r', aspect='auto')
            ax2.set_xticks(range(len(shop_names)))
            ax2.set_xticklabels(shop_names, rotation=45, ha='right', fontsize=8)
            ax2.set_yticks(range(len(metric_names)))
            ax2.set_yticklabels(metric_names)
            ax2.set_title('标准化指标值 (0-1)')
            
            # Add colorbar
            cbar = plt.colorbar(im2, ax=ax2)
            cbar.set_label('标准化值')
            
            plt.tight_layout()
            plot_path = self.output_dir / "shop_performance_heatmap.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            logger.info(f"Shop performance heatmap saved to {plot_path}")
            return str(plot_path)
            
        except Exception as e:
            logger.error(f"Error creating shop performance heatmap: {e}")
            return None
    
    def generate_complete_report(self) -> str:
        """
        Generate complete analysis report with all components.
        
        Returns:
            str: Path to main report directory
        """
        logger.info("Generating comprehensive integrated backtest report...")
        
        # 1. Generate executive summary
        summary_path = self.generate_executive_summary()
        
        # 2. Create all visualizations
        plot_paths = self.create_performance_visualizations()
        
        # 3. Create detailed CSV exports
        self._export_detailed_data()
        
        # 4. Create summary index file
        self._create_index_file(summary_path, plot_paths)
        
        logger.info(f"Complete report generated in {self.output_dir}")
        return str(self.output_dir)
    
    def _export_detailed_data(self):
        """Export detailed data to CSV files."""
        if not self.results_data or "error" in self.results_data:
            return
        
        detailed_results = self.results_data.get("detailed_results", [])
        
        # Export product-level results
        product_data = []
        for result in detailed_results:
            if not result.get('has_error', True):
                product_data.append({
                    'window_start': result['window_start'],
                    'window_end': result['window_end'],
                    'goods_name': result['product_info']['goods_name'],
                    'total_actual_sales': result['total_actual_sales'],
                    'total_predicted_sales': result['total_predicted_sales'],
                    'product_level_mae': result['product_level_mae'],
                    'product_level_mape': result['product_level_mape'],
                    'distribution_accuracy': result['distribution_accuracy'],
                    'percentage_mae': result['percentage_mae']
                })
        
        if product_data:
            product_df = pd.DataFrame(product_data)
            product_df.to_csv(self.output_dir / "product_level_results.csv", 
                             index=False, encoding='utf-8')
        
        # Export shop-level results
        shop_data = []
        for result in detailed_results:
            if not result.get('has_error', True):
                for shop_metric in result.get('shop_metrics', []):
                    shop_data.append({
                        'window_start': result['window_start'],
                        'window_end': result['window_end'],
                        'goods_name': result['product_info']['goods_name'],
                        'shop_code': shop_metric['shop_code'],
                        'shop_name': shop_metric['shop_name'],
                        'actual_sales': shop_metric['actual_sales'],
                        'predicted_sales': shop_metric['predicted_sales'],
                        'actual_percentage': shop_metric['actual_percentage'],
                        'predicted_percentage': shop_metric['predicted_percentage'],
                        'mae': shop_metric['mae'],
                        'mape': shop_metric['mape'],
                        'percentage_error': shop_metric['percentage_error']
                    })
        
        if shop_data:
            shop_df = pd.DataFrame(shop_data)
            shop_df.to_csv(self.output_dir / "shop_level_results.csv", 
                          index=False, encoding='utf-8')
    
    def _create_index_file(self, summary_path: str, plot_paths: List[str]):
        """Create index HTML file for easy navigation."""
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>集成店铺级预测回测分析报告</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; line-height: 1.6; }}
        h1 {{ color: #333; border-bottom: 2px solid #333; }}
        h2 {{ color: #666; }}
        .section {{ margin: 20px 0; padding: 20px; border: 1px solid #ddd; border-radius: 5px; }}
        .plot-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }}
        .plot-item {{ text-align: center; }}
        .plot-item img {{ max-width: 100%; height: auto; border: 1px solid #ccc; }}
        .file-link {{ display: inline-block; margin: 5px; padding: 10px; background: #f0f0f0; text-decoration: none; border-radius: 3px; }}
        .file-link:hover {{ background: #e0e0e0; }}
    </style>
</head>
<body>
    <h1>集成店铺级预测回测分析报告</h1>
    <p><em>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</em></p>
    
    <div class="section">
        <h2>📊 执行摘要</h2>
        <p><a href="{Path(summary_path).name}" class="file-link">查看执行摘要 (Markdown)</a></p>
    </div>
    
    <div class="section">
        <h2>📈 性能分析图表</h2>
        <div class="plot-grid">
"""
        
        # Add plot images
        for plot_path in plot_paths:
            if plot_path:
                plot_name = Path(plot_path).stem.replace('_', ' ').title()
                html_content += f"""
            <div class="plot-item">
                <h3>{plot_name}</h3>
                <img src="{Path(plot_path).name}" alt="{plot_name}">
            </div>
"""
        
        html_content += """
        </div>
    </div>
    
    <div class="section">
        <h2>📋 详细数据文件</h2>
        <p>以下文件包含完整的分析数据，可用于进一步分析：</p>
        <a href="product_level_results.csv" class="file-link">产品级结果 (CSV)</a>
        <a href="shop_level_results.csv" class="file-link">店铺级结果 (CSV)</a>
    </div>
    
    <div class="section">
        <h2>🔧 技术说明</h2>
        <p>本报告基于集成的店铺级预测回测系统生成，结合了产品级总量预测和店铺级分布预测。</p>
        <p>主要指标说明：</p>
        <ul>
            <li><strong>MAE (平均绝对误差)</strong>: 预测值与实际值之间的平均绝对差异</li>
            <li><strong>MAPE (平均绝对百分比误差)</strong>: 预测误差相对于实际值的百分比</li>
            <li><strong>分布准确度</strong>: 店铺销量分布预测的准确性指标</li>
            <li><strong>百分比误差</strong>: 店铺销量占比预测的误差</li>
        </ul>
    </div>
</body>
</html>
"""
        
        index_path = self.output_dir / "index.html"
        with open(index_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"Index file created at {index_path}")

def main():
    """Main function for command-line usage."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Generate integrated backtest analysis report')
    parser.add_argument('--results-file', required=True, help='Path to results JSON file')
    parser.add_argument('--output-dir', help='Output directory (default: same as results file)')
    
    args = parser.parse_args()
    
    # Initialize reporter
    reporter = IntegratedBacktestReporter(args.results_file)
    
    # Set custom output directory if provided
    if args.output_dir:
        reporter.output_dir = Path(args.output_dir)
        reporter.output_dir.mkdir(exist_ok=True, parents=True)
    
    # Generate complete report
    report_dir = reporter.generate_complete_report()
    
    print(f"Complete analysis report generated in: {report_dir}")
    print(f"Open {report_dir}/index.html in a web browser to view the report")

if __name__ == "__main__":
    main()