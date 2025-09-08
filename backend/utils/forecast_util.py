import pandas as pd
from pathlib import Path
import logging
from typing import List, Dict, Any
from datetime import datetime
import json

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def resolve_data_file_path(file_path: str) -> Path:
    """
    Resolve data file path relative to project root.
    
    Args:
        file_path (str): Path to the data file (can be relative or absolute)
        
    Returns:
        Path: Resolved path to the data file
    """
    path = Path(file_path)
    
    # If absolute path, return as-is
    if path.is_absolute():
        return path
    
    # Try relative to current directory first
    if path.exists():
        return path
    
    # Try relative to parent directory (project root)
    # Go up from backend to project root
    backend_dir = Path(__file__).parent.parent
    parent_path = backend_dir.parent / file_path
    if parent_path.exists():
        return parent_path
    
    # Try relative to backend directory
    backend_path = backend_dir / file_path
    if backend_path.exists():
        return backend_path
    
    # Return original path if not found (will let the calling code handle the error)
    return path

def extract_candidate_test_inputs(csv_file_path: str, output_json_path: str | None = None) -> List[Dict[str, Any]]:
    """
    Extract candidate test input data from a CSV file.
    
    Args:
        csv_file_path (str): Path to the CSV file
        output_json_path (str | None): Optional path to save the candidates as JSON file
    
    Returns:
        List[Dict[str, Any]]: List of dictionaries, each containing candidate test input data
    """
    try:
        df = pd.read_csv(csv_file_path)
    except FileNotFoundError:
        logger.error("The file %s was not found", csv_file_path)
        return []
    
    # Check if required columns exist
    required_cols = ['goods_name', 'category']
    missing_cols = [col for col in required_cols if col not in df.columns]
    
    if missing_cols:
        logger.error("CSV file %s does not contain required columns: %s", 
                    csv_file_path, missing_cols)
        return []
    
    # Group by category, goods_name, city, shop_name to get unique combinations
    grouped = df.groupby(['category', 'goods_name']).first().reset_index()
    
    candidates = []
    for _, row in grouped.iterrows():
        candidate = {
            "category": row['category'],
            "goods_name": row['goods_name'],
        }
        candidates.append(candidate)
    
    # Save to JSON file if path is provided
    if output_json_path:
        output_path = Path(output_json_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(candidates, f, ensure_ascii=False, indent=2)
        
        logger.info("Saved %d candidate test inputs to %s", len(candidates), output_json_path)
    
    return candidates

def display_goods_statistics(csv_file_path: str) -> None:
    """
    Display statistics about goods in the CSV file:
    - Number of unique goods_name
    - Number of unique goods_code
    - Historical data time range for each goods
    - City distribution
    
    Args:
        csv_file_path (str): Path to the CSV file
    """
    try:
        df = pd.read_csv(csv_file_path)
    except FileNotFoundError:
        logger.error("The file %s was not found", csv_file_path)
        return
    
    # Check for required columns
    if 'goods_name' not in df.columns:
        logger.error("CSV file %s does not contain required column: goods_name", csv_file_path)
        return
    
    # Count unique goods_name
    unique_goods_names = df['goods_name'].nunique()
    print(f"\nStatistics for {csv_file_path}:")
    print(f"Number of unique goods names: {unique_goods_names}")
    
    # Count unique goods_code if available
    if 'goods_code' in df.columns:
        unique_goods_codes = df['goods_code'].nunique()
        print(f"Number of unique goods codes: {unique_goods_codes}")
    else:
        print("Column 'goods_code' not found in the CSV file")
    
    # Display city distribution
    if 'city' in df.columns:
        print("\nCity Distribution:")
        print("-" * 50)
        
        # Get city counts
        city_counts = df['city'].value_counts()
        total_records = len(df)
        
        print(f"{'City':<20} | {'Count':<10} | {'Percentage':<10}")
        print("-" * 50)
        
        for city, count in city_counts.items():
            percentage = (count / total_records) * 100
            print(f"{city:<20} | {count:<10} | {percentage:>6.2f}%")
        
        print("-" * 50)
        print(f"Total unique cities: {len(city_counts)}")
        
        # Show shop distribution per city if shop_name exists
        if 'shop_name' in df.columns:
            print("\nShops per City:")
            print("-" * 40)
            city_shop_counts = df.groupby('city')['shop_name'].nunique().sort_values(ascending=False)
            for city, shop_count in city_shop_counts.items():
                print(f"{city:<20} | {shop_count:>3} shops")
    else:
        print("\nColumn 'city' not found in the CSV file")
    
    # Check if dt column exists for time range analysis
    if 'dt' not in df.columns:
        logger.error("CSV file %s does not contain required column: dt", csv_file_path)
        return
    
    # Convert dt to datetime with the correct format (YEARMONTHDAY, e.g., 20240430)
    try:
        df['dt'] = pd.to_datetime(df['dt'], format='%Y%m%d')
    except Exception as e:
        logger.error("Failed to convert 'dt' column to datetime: %s", str(e))
        return
    
    # Get time range for each goods
    print("\nTime range for each goods:")
    print("-" * 80)
    print(f"{'Goods Name':<40} | {'First Date':<12} | {'Last Date':<12} | {'Days':<5}")
    print("-" * 80)
    
    goods_groups = df.groupby('goods_name')
    for goods_name, group in goods_groups:
        min_date = group['dt'].min()
        max_date = group['dt'].max()
        days_range = (max_date - min_date).days + 1  # +1 to include both start and end dates
        
        # Truncate long goods names
        display_name = goods_name[:38] + '..' if len(goods_name) > 38 else goods_name
        
        print(f"{display_name:<40} | {min_date.strftime('%Y-%m-%d'):<12} | {max_date.strftime('%Y-%m-%d'):<12} | {days_range:<5}")

def main():
    """Main function to demonstrate the utility functions."""
    # Use relative path to find the CSV file
    base_dir = Path(__file__).parents[1]
    csv_file_path = base_dir / "wm_microsoft_poc_0610.csv"
    
    if not csv_file_path.exists():
        logger.error(f"CSV file not found at {csv_file_path}")
        return
        
    print("\n=== Candidate Test Inputs ===\n")
    
    # Define output JSON file path
    output_json_path = base_dir / "test_products.json"
    
    # Extract candidates and save to JSON
    candidates = extract_candidate_test_inputs(str(csv_file_path), str(output_json_path))
    
    print(f"Total unique candidates found: {len(candidates)}")
    print(f"Candidates saved to: {output_json_path}\n")
    
    # Display first 10 candidates as examples
    print("First 10 candidates:")
    for i, candidate in enumerate(candidates[:10], 1):
        print(f"Candidate #{i}:")
        for key, value in candidate.items():
            print(f"  {key}: {value}")
        print()
    
    print("\n=== Goods Statistics ===\n")
    display_goods_statistics(str(csv_file_path))

if __name__ == "__main__":
    main()
