#!/usr/bin/env python3
"""
Startup script for the Sales Forecasting API server.
"""

import sys
import os
from pathlib import Path

# Add backend directory to Python path
current_dir = Path(__file__).parent
backend_dir = current_dir / "backend"
sys.path.insert(0, str(backend_dir))

def main():
    """Start the FastAPI server."""
    try:
        import uvicorn
    except ImportError:
        print("Error: uvicorn is not installed. Please install it with:")
        print("pip install uvicorn[standard]")
        sys.exit(1)
    
    print("Starting Sales Forecasting API Server...")
    print("API will be available at: http://localhost:8000")
    print("API documentation at: http://localhost:8000/docs")
    print("Press Ctrl+C to stop the server")
    
    # Change working directory to backend
    os.chdir(str(backend_dir))
    
    # Use module string for reload to work properly
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
        access_log=False  # Disable HTTP request logging
    )

if __name__ == "__main__":
    main()