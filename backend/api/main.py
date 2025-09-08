#!/usr/bin/env python3
"""
FastAPI application for the forecasting system.
Provides REST API endpoints to trigger forecasting and retrieve results.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
import pandas as pd
import json
import logging
from pathlib import Path
from datetime import datetime
import uuid
import asyncio
from concurrent.futures import ThreadPoolExecutor
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from forecasting_system import (
    read_and_filter_data, construct_prompt, call_llm_api, 
    parse_llm_response, log_prompt_response
)
from core.llm_service.facade import call_llm_api_with_raw
from forecast_store_percentage import ShopPercentageForecaster
from core.job_persistence import get_job_persistence_manager

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Retail Sales Forecasting API",
    description="API for triggering sales forecasting and retrieving results",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Job persistence manager
job_manager = get_job_persistence_manager()

# Load existing jobs from persistent storage on startup
forecast_jobs: Dict[str, Dict] = job_manager.load_all_jobs()
executor = ThreadPoolExecutor(max_workers=4)

logger.info(f"Loaded {len(forecast_jobs)} existing jobs from persistent storage")

# Pydantic models for API requests/responses
class ForecastRequest(BaseModel):
    data_path: str = Field(..., description="Path to the CSV data file")
    goods_code: str = Field(..., description="Product goods code")
    goods_name: Optional[str] = Field(None, description="Product name")
    category: Optional[str] = Field(None, description="Product category")
    original_price: Optional[float] = Field(None, description="Original price of the product")
    sale_price: Optional[float] = Field(None, description="Sale price of the product")
    discount_rate: Optional[float] = Field(None, description="Discount rate percentage")
    promotion_period: str = Field(..., description="Promotion period (e.g., '2024-11-01~2024-11-14')")
    forecast_type: str = Field("product", description="Type of forecast: 'product' or 'shop_percentage'")
    history_days: Optional[int] = Field(365, description="Number of historical days to include (default: 365)")

class ShopPercentageForecastRequest(BaseModel):
    data_path: str = Field(..., description="Path to the CSV data file")
    goods_code: str = Field(..., description="Product goods code")
    promotion_period: str = Field(..., description="Promotion period (e.g., '2024-11-01~2024-11-14')")

class ForecastJob(BaseModel):
    job_id: str
    status: str  # "pending", "running", "completed", "failed"
    request_data: Dict[str, Any]
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class ForecastResult(BaseModel):
    job_id: str
    status: str
    forecast_data: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None

class ProductInfo(BaseModel):
    goods_code: str
    goods_name: str
    category: Optional[str] = None
    org_prc: Optional[float] = None
    sale_price: Optional[float] = None
    discount: Optional[float] = None
    price_range: Optional[Dict[str, float]] = None

class DataFileAnalysisResponse(BaseModel):
    data_file: str
    total_records: int
    unique_products: List[ProductInfo]
    date_range: Dict[str, str]

@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Sales Forecasting API",
        "version": "1.0.0",
        "endpoints": [
            "/health",
            "/forecast",
            "/forecast/product",
            "/forecast/shop-percentage", 
            "/jobs/{job_id}",
            "/jobs",
            "/jobs/storage/info",
            "/jobs/storage/cleanup",
            "/analyze-data-file/{data_file}",
            "/historical-data"
        ]
    }

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0"
    }

@app.post("/forecast", response_model=Dict[str, str])
async def create_forecast(
    request: ForecastRequest,
    background_tasks: BackgroundTasks
):
    """Create a new forecast job (unified endpoint)."""
    forecast_type = getattr(request, 'forecast_type', 'product')
    
    if forecast_type == 'product':
        return await create_product_forecast(request, background_tasks)
    elif forecast_type == 'shop_percentage':
        # Convert to shop percentage request
        shop_request = ShopPercentageForecastRequest(
            data_path=request.data_path,
            goods_code=request.goods_code,
            promotion_period=request.promotion_period
        )
        return await create_shop_percentage_forecast(shop_request, background_tasks)
    else:
        raise HTTPException(status_code=400, detail="Invalid forecast_type. Must be 'product' or 'shop_percentage'")

@app.post("/forecast/product", response_model=Dict[str, str])
async def create_product_forecast(
    request: ForecastRequest,
    background_tasks: BackgroundTasks
):
    """Create a new product-level sales forecast job."""
    job_id = str(uuid.uuid4())
    
    # Create job record
    job = {
        "job_id": job_id,
        "status": "pending",
        "request_data": request.dict(),
        "created_at": datetime.now().isoformat(),
        "started_at": None,
        "completed_at": None,
        "result": None,
        "error": None
    }
    
    forecast_jobs[job_id] = job
    job_manager.save_job(job_id, job)
    
    # Start background task
    background_tasks.add_task(run_product_forecast, job_id, request)
    
    return {"job_id": job_id, "status": "pending"}

@app.post("/forecast/shop-percentage", response_model=Dict[str, str])
async def create_shop_percentage_forecast(
    request: ShopPercentageForecastRequest,
    background_tasks: BackgroundTasks
):
    """Create a new shop percentage distribution forecast job."""
    job_id = str(uuid.uuid4())
    
    # Create job record
    job = {
        "job_id": job_id,
        "status": "pending", 
        "request_data": request.dict(),
        "created_at": datetime.now().isoformat(),
        "started_at": None,
        "completed_at": None,
        "result": None,
        "error": None
    }
    
    forecast_jobs[job_id] = job
    job_manager.save_job(job_id, job)
    
    # Start background task
    background_tasks.add_task(run_shop_percentage_forecast, job_id, request)
    
    return {"job_id": job_id, "status": "pending"}

@app.get("/jobs/{job_id}", response_model=ForecastJob)
async def get_job_status(job_id: str):
    """Get the status and result of a specific forecast job."""
    if job_id not in forecast_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return forecast_jobs[job_id]

@app.get("/jobs", response_model=List[ForecastJob])
async def list_jobs():
    """List all forecast jobs sorted by creation date (newest first)."""
    return job_manager.list_jobs()

@app.delete("/jobs/{job_id}")
async def delete_job(job_id: str):
    """Delete a forecast job."""
    if job_id not in forecast_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    del forecast_jobs[job_id]
    job_manager.delete_job(job_id)
    return {"message": "Job deleted successfully"}

@app.get("/jobs/storage/info")
async def get_storage_info():
    """Get information about job storage."""
    return job_manager.get_storage_info()

@app.post("/jobs/storage/cleanup")
async def cleanup_old_jobs(days_to_keep: int = 30):
    """Clean up jobs older than specified days."""
    deleted_count = job_manager.cleanup_old_jobs(days_to_keep)
    
    # Also clean up the in-memory cache
    updated_jobs = job_manager.load_all_jobs()
    forecast_jobs.clear()
    forecast_jobs.update(updated_jobs)
    
    return {
        "message": f"Cleaned up {deleted_count} old jobs",
        "deleted_count": deleted_count,
        "remaining_jobs": len(forecast_jobs)
    }

@app.get("/analyze-data-file/{data_file}", response_model=DataFileAnalysisResponse)
async def analyze_data_file(data_file: str):
    """Analyze a data file to extract unique product codes and names."""
    try:
        # Resolve file path
        from utils.forecast_util import resolve_data_file_path
        file_path = resolve_data_file_path(data_file)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail=f"Data file '{data_file}' not found")
        
        # Read the CSV file
        df = pd.read_csv(file_path)
        
        if df.empty:
            raise HTTPException(status_code=400, detail="Data file is empty")
        
        # Extract unique products with their codes, names, and pricing info
        unique_products = []
        
        # Check if required columns exist
        required_columns = ['goods_code', 'goods_name']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise HTTPException(
                status_code=400, 
                detail=f"Missing required columns: {missing_columns}. Available columns: {list(df.columns)}"
            )
        
        # Get available pricing and category columns
        pricing_columns = ['org_prc', 'sale_price', 'discount']
        category_columns = ['category']
        
        # Build columns to extract
        columns_to_extract = ['goods_code', 'goods_name']
        for col in pricing_columns + category_columns:
            if col in df.columns:
                columns_to_extract.append(col)
        
        # Get unique product combinations with pricing and category info
        # First get basic product info
        product_df = df[['goods_code', 'goods_name']].drop_duplicates().dropna()
        
        for _, row in product_df.iterrows():
            goods_code = str(row['goods_code'])
            goods_name = str(row['goods_name'])
            
            # Filter data for this specific product
            product_data = df[df['goods_code'] == row['goods_code']]
            
            # Extract category
            category = None
            if 'category' in df.columns:
                categories = product_data['category'].dropna().unique()
                if len(categories) > 0:
                    category = str(categories[0])  # Take the first non-null category
            
            # Extract pricing info
            org_prc = None
            sale_price = None
            discount = None
            price_range = {}
            
            if 'org_prc' in df.columns:
                org_prices = product_data['org_prc'].dropna()
                if len(org_prices) > 0:
                    org_prc = float(org_prices.mean())
                    price_range['org_prc_min'] = float(org_prices.min())
                    price_range['org_prc_max'] = float(org_prices.max())
            
            if 'sale_price' in df.columns:
                sale_prices = product_data['sale_price'].dropna()
                if len(sale_prices) > 0:
                    sale_price = float(sale_prices.mean())
                    price_range['sale_price_min'] = float(sale_prices.min())
                    price_range['sale_price_max'] = float(sale_prices.max())
            
            if 'discount' in df.columns:
                discounts = product_data['discount'].dropna()
                if len(discounts) > 0:
                    discount = float(discounts.mean())
            
            unique_products.append(ProductInfo(
                goods_code=goods_code,
                goods_name=goods_name,
                category=category,
                org_prc=org_prc,
                sale_price=sale_price,
                discount=discount,
                price_range=price_range if price_range else None
            ))
        
        # Sort by goods_code for consistent ordering
        unique_products.sort(key=lambda x: x.goods_code)
        
        # Get date range if date column exists
        date_range = {"start": "Unknown", "end": "Unknown"}
        date_columns = ['dt', 'date', 'Date']
        date_col = None
        
        for col in date_columns:
            if col in df.columns:
                date_col = col
                break
        
        if date_col:
            try:
                # Convert date column to datetime
                df_dates = df[date_col].dropna()
                if not df_dates.empty:
                    # Handle different date formats
                    if df_dates.dtype == 'int64' or df_dates.dtype == 'float64':
                        # YYYYMMDD format
                        df_dates = pd.to_datetime(df_dates.astype(str), format='%Y%m%d', errors='coerce')
                    else:
                        # String format
                        df_dates = pd.to_datetime(df_dates, errors='coerce')
                    
                    df_dates = df_dates.dropna()
                    if not df_dates.empty:
                        date_range = {
                            "start": df_dates.min().strftime('%Y-%m-%d'),
                            "end": df_dates.max().strftime('%Y-%m-%d')
                        }
            except Exception as e:
                logger.warning(f"Could not parse dates: {str(e)}")
        
        return DataFileAnalysisResponse(
            data_file=data_file,
            total_records=len(df),
            unique_products=unique_products,
            date_range=date_range
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing data file {data_file}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error analyzing data file: {str(e)}")

async def run_product_forecast(job_id: str, request: ForecastRequest):
    """Run product-level forecast in background."""
    try:
        # Update job status
        forecast_jobs[job_id]["status"] = "running"
        forecast_jobs[job_id]["started_at"] = datetime.now().isoformat()
        job_manager.save_job(job_id, forecast_jobs[job_id])
        
        # Run forecast in thread pool
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            executor, execute_product_forecast, request
        )
        
        # Update job with result
        forecast_jobs[job_id]["status"] = "completed"
        forecast_jobs[job_id]["completed_at"] = datetime.now().isoformat()
        forecast_jobs[job_id]["result"] = result
        job_manager.save_job(job_id, forecast_jobs[job_id])
        
    except Exception as e:
        logger.error(f"Forecast job {job_id} failed: {str(e)}")
        forecast_jobs[job_id]["status"] = "failed"
        forecast_jobs[job_id]["completed_at"] = datetime.now().isoformat()
        forecast_jobs[job_id]["error"] = str(e)
        job_manager.save_job(job_id, forecast_jobs[job_id])

async def run_shop_percentage_forecast(job_id: str, request: ShopPercentageForecastRequest):
    """Run shop percentage forecast in background."""
    try:
        # Update job status
        forecast_jobs[job_id]["status"] = "running"
        forecast_jobs[job_id]["started_at"] = datetime.now().isoformat()
        job_manager.save_job(job_id, forecast_jobs[job_id])
        
        # Run forecast in thread pool
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            executor, execute_shop_percentage_forecast, request
        )
        
        # Update job with result
        forecast_jobs[job_id]["status"] = "completed"
        forecast_jobs[job_id]["completed_at"] = datetime.now().isoformat()
        forecast_jobs[job_id]["result"] = result
        job_manager.save_job(job_id, forecast_jobs[job_id])
        
    except Exception as e:
        logger.error(f"Shop forecast job {job_id} failed: {str(e)}")
        forecast_jobs[job_id]["status"] = "failed"
        forecast_jobs[job_id]["completed_at"] = datetime.now().isoformat()
        forecast_jobs[job_id]["error"] = str(e)
        job_manager.save_job(job_id, forecast_jobs[job_id])

def prepare_historical_data_for_chart(df: pd.DataFrame, forecast_start_date: str) -> List[Dict[str, Any]]:
    """
    Prepare historical sales data for time series visualization.
    
    Args:
        df: DataFrame with historical sales data
        forecast_start_date: Start date of forecast period (YYYY-MM-DD format)
        
    Returns:
        List of dictionaries with date and sales data for charting
    """
    try:
        if df.empty:
            return []
        
        # Create a working copy
        df_work = df.copy()
        
        # Convert date column to datetime
        def parse_date(x):
            try:
                if pd.notna(x):
                    return pd.to_datetime(str(int(float(x))), format='%Y%m%d')
                return pd.NaT
            except (ValueError, TypeError):
                return pd.NaT
        
        df_work['date_parsed'] = df_work['Date'].apply(parse_date)
        
        # Filter data to before forecast start date
        forecast_start = pd.to_datetime(forecast_start_date)
        df_work = df_work[df_work['date_parsed'] < forecast_start]
        
        # Group by date and sum sales, also check if any promotion occurred on that date
        daily_data = df_work.groupby('date_parsed').agg({
            'Sales': 'sum',
            'On Promotion': 'max'  # If any record has promotion=1 on that date, the day is promotional
        }).reset_index()
        daily_data = daily_data.sort_values('date_parsed')
        
        # Take last 365 days for visualization (adjustable)
        max_days = 365
        if len(daily_data) > max_days:
            daily_data = daily_data.tail(max_days)
        
        # Format for chart
        chart_data = []
        for _, row in daily_data.iterrows():
            chart_data.append({
                'date': row['date_parsed'].strftime('%Y-%m-%d'),
                'sales': int(row['Sales']),
                'type': 'historical',
                'is_promotion': bool(row['On Promotion'])
            })
        
        return chart_data
        
    except Exception as e:
        logging.error(f"Error preparing historical data for chart: {str(e)}")
        return []

def execute_product_forecast(request: ForecastRequest) -> Dict[str, Any]:
    """Execute product-level forecast."""
    try:
        # Read and filter data (using goods_code as product identifier)
        df = read_and_filter_data(
            request.data_path,
            request.goods_code
        )
        
        if df.empty:
            raise ValueError("No data found for the specified parameters")
        
        # Parse promotion period - handle both '~' and 'to' formats
        if '~' in request.promotion_period:
            start_date, end_date = request.promotion_period.split('~')
        elif ' to ' in request.promotion_period:
            start_date, end_date = request.promotion_period.split(' to ')
        else:
            raise ValueError("Invalid promotion period format. Expected format: 'YYYY-MM-DD ~ YYYY-MM-DD' or 'YYYY-MM-DD to YYYY-MM-DD'")
        
        start_date = start_date.strip()
        end_date = end_date.strip()
        
        # Construct prompt
        prediction_task = {
            'goods_code': request.goods_code,
            'goods_name': request.goods_name or f"Product {request.goods_code}",
            'category': request.category,
            'original_price': request.original_price,
            'sale_price': request.sale_price,
            'discount_rate': request.discount_rate,
            'promotion_period': f"{start_date} to {end_date}",
            'start_date': start_date,
            'end_date': end_date,
            'history_days': request.history_days or 365
        }
        
        prompt = construct_prompt(df, prediction_task)
        
        # Call LLM API
        product_details = {
            'goods_code': request.goods_code,
            'goods_name': request.goods_name or f"Product {request.goods_code}",
            'category': request.category,
            'original_price': request.original_price,
            'sale_price': request.sale_price,
            'discount_rate': request.discount_rate
        }
        llm_response = call_llm_api_with_raw(prompt, product_details)
        
        # Extract parsed data and raw response
        parsed_result = llm_response['forecast_data']
        raw_response = llm_response['raw_response']
        
        # Prepare historical data for time series visualization
        historical_data = prepare_historical_data_for_chart(df, start_date)
        
        return {
            "forecast_type": "product",
            "goods_code": request.goods_code,
            "goods_name": request.goods_name,
            "category": request.category,
            "original_price": request.original_price,
            "sale_price": request.sale_price,
            "discount_rate": request.discount_rate,
            "promotion_period": request.promotion_period,
            "forecast_result": parsed_result,
            "historical_data": historical_data,
            "data_points_used": len(df),
            "raw_prompt": prompt,
            "raw_response": raw_response
        }
        
    except Exception as e:
        logger.error(f"Product forecast execution failed: {str(e)}")
        raise

def execute_shop_percentage_forecast(request: ShopPercentageForecastRequest) -> Dict[str, Any]:
    """Execute shop percentage forecast."""
    try:
        # Create forecaster
        forecaster = ShopPercentageForecaster(request.data_path)
        
        # Run forecast using the main method which handles all the logic internally
        result = forecaster.forecast_shop_percentages(
            goods_identifier=request.goods_code,
            promotion_period=request.promotion_period,
            identifier_type='code',
            lookback_months=3
        )
        
        # Calculate shop count from result
        shop_count = 0
        if isinstance(result, dict) and 'shop_percentages' in result:
            shop_percentages = result['shop_percentages']
            if isinstance(shop_percentages, list):
                shop_count = len(shop_percentages)
            elif isinstance(shop_percentages, dict):
                shop_count = len(shop_percentages)
        
        # Extract raw prompt and response from the result
        raw_prompt = result.get('raw_prompt', '')
        raw_response = result.get('raw_response', '')
        
        return {
            "forecast_type": "shop_percentage",
            "goods_code": request.goods_code,
            "promotion_period": request.promotion_period,
            "forecast_result": result,
            "shop_count": shop_count,
            "raw_prompt": raw_prompt,
            "raw_response": raw_response
        }
        
    except Exception as e:
        logger.error(f"Shop percentage forecast execution failed: {str(e)}")
        raise

@app.post("/historical-data")
async def get_historical_data(request: Dict[str, Any]):
    """Get historical data for a product."""
    try:
        data_path = request.get("data_path")
        goods_code = request.get("goods_code")
        forecast_date = request.get("forecast_date")
        
        if not all([data_path, goods_code]):
            raise HTTPException(status_code=400, detail="Missing required fields: data_path, goods_code")
        
        # Read and filter data
        df = read_and_filter_data(data_path, goods_code)
        
        if df.empty:
            return {"historical_data": []}
        
        # Convert to historical data format
        historical_data = []
        for _, row in df.iterrows():
            historical_data.append({
                "date": str(row.get('Date', '')),
                "sales": float(row.get('Sales', 0)),
                "is_promotion": bool(row.get('On Promotion', False))
            })
        
        return {"historical_data": historical_data}
        
    except Exception as e:
        logger.error(f"Historical data retrieval failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve historical data: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
