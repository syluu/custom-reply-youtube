#!/usr/bin/env python3
"""
Setup script for YouTube Auto Reply Tool
Ensures all dependencies are properly configured
"""

import subprocess
import sys
import os
from pathlib import Path

def install_playwright():
    """Install Playwright browsers"""
    try:
        print("Installing Playwright browsers...")
        subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)
        print("✅ Playwright browsers installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install Playwright browsers: {e}")
        return False

def check_requirements():
    """Check if all requirements are installed"""
    try:
        import streamlit
        import playwright
        import openai
        import gspread
        import pandas
        print("✅ All required packages are installed")
        return True
    except ImportError as e:
        print(f"❌ Missing package: {e}")
        print("Please run: pip install -r requirements.txt")
        return False

def setup_directories():
    """Create necessary directories"""
    directories = ["assets", "logs"]
    
    for dir_name in directories:
        dir_path = Path(dir_name)
        dir_path.mkdir(exist_ok=True)
        print(f"✅ Directory created/verified: {dir_name}")
    
    return True

def main():
    """Main setup function"""
    print("🤖 YouTube Auto Reply Tool - Setup")
    print("=" * 50)
    
    # Change to script directory
    script_dir = Path(__file__).parent
    os.chdir(script_dir)
    
    # Setup directories
    if not setup_directories():
        return 1
    
    # Check requirements
    if not check_requirements():
        print("Please install requirements first:")
        print("pip install -r requirements.txt")
        return 1
    
    # Install Playwright
    if not install_playwright():
        return 1
    
    print("=" * 50)
    print("✅ Setup completed successfully!")
    print("You can now run the application with: python main.py")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())