"""
Utility script to inspect the CSV file and understand why products might not be found.
"""
import pandas as pd
import json
from pathlib import Path
import sys

def inspect_csv_and_products():
    # Load the CSV file
    from utils.forecast_util import resolve_data_file_path
    csv_path = resolve_data_file_path("merged_by_product.csv")
    if not csv_path.exists():
        print(f"Error: CSV file not found at {csv_path}")
        sys.exit(1)
    
    print(f"Loading CSV from: {csv_path}")
    df = pd.read_csv(csv_path)
    print(f"CSV loaded successfully with {len(df)} rows and {len(df.columns)} columns")
    print(f"Columns: {list(df.columns)}")
    
    # Check for goods_name column
    if 'goods_name' not in df.columns:
        print("ERROR: 'goods_name' column not found in CSV!")
        print("Available columns:", list(df.columns))
        return
    
    # Get unique products from CSV
    unique_products_csv = df['goods_name'].unique()
    print(f"\nFound {len(unique_products_csv)} unique products in CSV")
    print("Sample products from CSV:")
    for i, product in enumerate(unique_products_csv[:10]):
        print(f"  {i+1}. {product}")
    
    # Load test products
    test_products_path = Path(__file__).parent / "input_data" / "products" / "test_products.json"
    if not test_products_path.exists():
        print(f"\nError: Test products file not found at {test_products_path}")
        return
    
    with open(test_products_path, 'r', encoding='utf-8') as f:
        test_products = json.load(f)
    
    print(f"\nLoaded {len(test_products)} test products")
    
    # Check each test product
    print("\nChecking test products against CSV:")
    exact_matches = 0
    partial_matches = 0
    no_matches = 0
    
    for i, product in enumerate(test_products):
        product_name = product['goods_name']
        print(f"\n{i+1}. Checking: {product_name}")
        
        # Exact match
        exact_match = df[df['goods_name'] == product_name]
        if not exact_match.empty:
            print(f"   ✓ EXACT MATCH: Found {len(exact_match)} rows")
            exact_matches += 1
            # Show date range
            if 'dt' in exact_match.columns:
                dates = pd.to_datetime(exact_match['dt'])
                print(f"   Date range: {dates.min()} to {dates.max()}")
        else:
            # Try case-insensitive
            case_insensitive = df[df['goods_name'].str.lower() == product_name.lower()]
            if not case_insensitive.empty:
                print(f"   ~ CASE-INSENSITIVE MATCH: Found {len(case_insensitive)} rows")
                print(f"   CSV name: '{case_insensitive['goods_name'].iloc[0]}'")
                partial_matches += 1
            else:
                # Try partial match
                partial = df[df['goods_name'].str.contains(product_name.split()[0], case=False, na=False)]
                if not partial.empty:
                    print(f"   ~ PARTIAL MATCH: Found {len(partial)} rows containing '{product_name.split()[0]}'")
                    print(f"   Sample matches: {partial['goods_name'].unique()[:3].tolist()}")
                    partial_matches += 1
                else:
                    print(f"   ✗ NO MATCH FOUND")
                    no_matches += 1
    
    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY:")
    print(f"  Exact matches: {exact_matches}/{len(test_products)}")
    print(f"  Partial matches: {partial_matches}/{len(test_products)}")
    print(f"  No matches: {no_matches}/{len(test_products)}")
    
    # Additional analysis
    print(f"\n{'='*60}")
    print("ADDITIONAL ANALYSIS:")
    
    # Check date column
    if 'dt' in df.columns:
        dates = pd.to_datetime(df['dt'])
        print(f"Date range in CSV: {dates.min()} to {dates.max()}")
    
    # Check required columns
    required_cols = ['dt', 'discount', 'sale_price', 'sale_qty', 'if_promotion']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        print(f"Missing required columns: {missing_cols}")
    else:
        print("All required columns are present")
    
    # Sample data for a product
    if exact_matches > 0:
        print("\nSample data from first matching product:")
        for product in test_products:
            sample_df = df[df['goods_name'] == product['goods_name']]
            if not sample_df.empty:
                print(f"\nProduct: {product['goods_name']}")
                print(sample_df[required_cols].head())
                break

if __name__ == "__main__":
    inspect_csv_and_products()
