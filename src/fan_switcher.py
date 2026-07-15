#!/usr/bin/env python3
"""
ASUS TUF Fan Control Switcher
Cycles through fan modes and displays a notification.
Designed to be bound to Fn+F5 or a custom shortcut.
"""

import os
import sys
import subprocess

# Add parent dir to path so we can import fan_backend
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.fan_backend import (
    get_current_mode_name,
    set_fan_mode,
    load_config,
    save_config
)

def send_notification(mode_name):
    titles = {
        "silent": "Silent Mode 🌙",
        "balanced": "Balanced Mode ⚡",
        "turbo": "Turbo Mode 🔥",
    }
    
    icons = {
        "silent": "weather-clear-night",
        "balanced": "preferences-system-power",
        "turbo": "applications-games",
    }
    
    title = titles.get(mode_name, f"Mode: {mode_name.capitalize()}")
    icon = icons.get(mode_name, "preferences-system-power")
    
    try:
        # Use libnotify via notify-send
        # We replace any existing notification from this app to avoid spam
        subprocess.run([
            "notify-send",
            "ASUS Fan Control",
            title,
            "-i", icon,
            "-h", "string:x-canonical-private-synchronous:asus-fan",
            "-t", "2000"
        ], check=False)
    except Exception as e:
        print(f"Failed to send notification: {e}")

def main():
    current_mode = get_current_mode_name()
    
    # Cycle order: balanced -> turbo -> silent -> balanced
    if current_mode == "balanced":
        next_mode = "turbo"
    elif current_mode == "turbo":
        next_mode = "silent"
    else:
        next_mode = "balanced"
        
    print(f"Switching from {current_mode} to {next_mode}...")
    
    success = set_fan_mode(next_mode)
    
    if success:
        # Disable auto mode if it was on
        config = load_config()
        if config.get("auto_mode", False):
            config["auto_mode"] = False
            save_config(config)
            
        send_notification(next_mode)
    else:
        try:
            subprocess.run([
                "notify-send",
                "ASUS Fan Control",
                "Gagal mengganti mode kipas!",
                "-i", "dialog-error",
                "-t", "3000"
            ], check=False)
        except:
            pass

if __name__ == "__main__":
    main()
