#!/bin/bash
# ===================================================
# Revenue Action Dashboard - Quick Start
# ===================================================
# Double-click this file to start the dashboard server
# Then open http://localhost:8080 in your browser
# Share the Network URL with your team for real-time access
# ===================================================

cd "$(dirname "$0")"
echo ""
echo "=========================================="
echo "  Starting Dashboard Server..."
echo "=========================================="
echo ""

# Check if Python 3 is available
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed!"
    echo "Please install Python 3 from https://www.python.org"
    read -p "Press Enter to exit..."
    exit 1
fi

# Check if tornado is installed
python3 -c "import tornado" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "Installing required package: tornado..."
    pip3 install tornado
fi

# Run the server
python3 server.py

# Keep terminal open if there was an error
read -p "Press Enter to exit..."
