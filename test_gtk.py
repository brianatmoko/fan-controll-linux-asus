import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gdk
print("Display before app run:", Gdk.Display.get_default())
