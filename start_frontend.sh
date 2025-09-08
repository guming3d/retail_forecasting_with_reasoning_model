#!/bin/bash

# Start script for the React frontend

echo "Starting Sales Forecasting Frontend..."
echo "Frontend will be available at: http://localhost:3000"
echo "Make sure the API server is running at: http://localhost:8000"
echo "Press Ctrl+C to stop the frontend"

# Navigate to frontend directory
cd frontend

# Install dependencies if node_modules doesn't exist
if [ ! -d "node_modules" ]; then
    echo "Installing frontend dependencies..."
    npm install
fi

# Start the React development server
npm start