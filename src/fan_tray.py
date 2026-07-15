#!/usr/bin/env python3
import os
import sys
import subprocess
import gi

gi.require_version('Gtk', '3.0')
try:
    gi.require_version('AyatanaAppIndicator3', '0.1')
    from gi.repository import AyatanaAppIndicator3 as appindicator
except ValueError:
    print("AyatanaAppIndicator3 not found. Tray icon will not be available.")
    appindicator = None

from gi.repository import Gtk, GLib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.fan_backend import AutoCurveDaemon, load_config, set_fan_mode

APP_ID = "id.fancontrol.asus.tuf.tray"
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class FanTray:
    def __init__(self):
        self.config = load_config()
        self.daemon = AutoCurveDaemon(self.config)
        
        # We start the daemon unconditionally to monitor external hotkeys
        self.daemon.start()

        if appindicator:
            self.indicator = appindicator.Indicator.new(
                APP_ID,
                "preferences-system-power",
                appindicator.IndicatorCategory.HARDWARE
            )
            self.indicator.set_status(appindicator.IndicatorStatus.ACTIVE)
            self.indicator.set_menu(self.build_menu())

    def build_menu(self):
        menu = Gtk.Menu()

        item_open = Gtk.MenuItem(label="Buka Dashboard")
        item_open.connect("activate", self.on_open)
        menu.append(item_open)

        menu.append(Gtk.SeparatorMenuItem())

        # Modes
        modes = [
            ("🌙 Silent", "silent"),
            ("⚡ Balanced", "balanced"),
            ("🔥 Turbo", "turbo")
        ]
        
        for label, mode in modes:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", self.on_set_mode, mode)
            menu.append(item)

        menu.append(Gtk.SeparatorMenuItem())

        item_quit = Gtk.MenuItem(label="Keluar")
        item_quit.connect("activate", self.on_quit)
        menu.append(item_quit)

        menu.show_all()
        return menu

    def on_open(self, _):
        # Open main.py GUI
        subprocess.Popen(["python3", os.path.join(APP_DIR, "main.py")])

    def on_set_mode(self, _, mode):
        # Disable auto mode if manually set
        if self.config.get("auto_mode"):
            self.config["auto_mode"] = False
            from src.fan_backend import save_config
            save_config(self.config)
            self.daemon.update_config(self.config)
            
        set_fan_mode(mode)

    def on_quit(self, _):
        self.daemon.stop()
        Gtk.main_quit()

def main():
    tray = FanTray()
    Gtk.main()

if __name__ == "__main__":
    main()
