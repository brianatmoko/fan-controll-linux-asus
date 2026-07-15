#!/usr/bin/env python3
"""
Entry point for ASUS TUF Fan Control GUI.
"""
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.fan_gui import main

if __name__ == "__main__":
    main()
