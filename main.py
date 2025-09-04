#!/usr/bin/env python3
"""
YouTube Auto Reply Tool - Main Entry Point
Run this script to start the Streamlit application
"""

import os
import sys
import subprocess
import asyncio
from pathlib import Path

# Fix Windows asyncio policy for Python 3.8+
if sys.platform.startswith('win'):
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

def main():
    """Main entry point for the application"""
    
    # Ensure we're in the correct directory
    script_dir = Path(__file__).parent
    os.chdir(script_dir)
    
    # Create assets directory if it doesn't exist
    assets_dir = Path("assets")
    assets_dir.mkdir(exist_ok=True)
    
    print("🤖 YouTube Auto Reply Tool")
    print("=" * 50)
    print("Starting Streamlit application...")
    print("Application will be available at: http://localhost:8501")
    print("=" * 50)
    
    try:
        # Run streamlit app
        subprocess.run([
            sys.executable, "-m", "streamlit", "run", 
            "streamlit_app.py",
            "--server.port=8501",
            "--server.headless=false",
            "--browser.gatherUsageStats=false"
        ])
        
    except KeyboardInterrupt:
        print("\n👋 Application stopped by user")
    except Exception as e:
        print(f"❌ Error starting application: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())