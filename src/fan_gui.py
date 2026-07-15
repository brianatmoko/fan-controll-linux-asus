#!/usr/bin/env python3
"""
ASUS TUF F15 Fan Control — GTK4 GUI
A premium dark-themed fan control application for Linux Mint.
"""

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib, Gdk, Pango
import threading
import sys
import os

# Add parent dir to path so we can import fan_backend
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.fan_backend import (
    load_config, save_config,
    set_fan_mode, get_current_mode_name,
    get_all_sensor_data,
    check_system_compatibility,
    is_thermal_policy_available,
    MODES,
)

# ─── CSS Theme ───────────────────────────────────────────────────────────────
APP_CSS = """
/* ── Base ── */
window {
    background-color: #0d0d0f;
    color: #e8e8ec;
}

/* ── Header Bar ── */
headerbar {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
    border-bottom: 1px solid rgba(99,102,241,0.3);
    padding: 6px 12px;
}
headerbar .title {
    font-family: 'Inter', sans-serif;
    font-weight: 700;
    font-size: 16px;
    color: #a5b4fc;
}

/* ── Tabs ── */
tabbar {
    background: #111114;
    border-bottom: 1px solid rgba(255,255,255,0.07);
}
tab {
    color: #9ca3af;
    font-family: 'Inter', sans-serif;
    font-size: 13px;
    padding: 8px 16px;
    border-radius: 8px 8px 0 0;
}
tab:checked {
    color: #a5b4fc;
    background: rgba(99,102,241,0.15);
}

/* ── Cards ── */
.card {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 16px;
    padding: 20px;
}
.card-title {
    font-family: 'Inter', sans-serif;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.5px;
    color: #6b7280;
    text-transform: uppercase;
}
.card-value {
    font-family: 'Inter', sans-serif;
    font-size: 42px;
    font-weight: 800;
    color: #f3f4f6;
    margin: 4px 0;
}
.card-unit {
    font-family: 'Inter', sans-serif;
    font-size: 14px;
    color: #6b7280;
}

/* ── Temperature Colors ── */
.temp-cool   { color: #34d399; }
.temp-warm   { color: #fbbf24; }
.temp-hot    { color: #f87171; }
.temp-turbo  { color: #ef4444; }

/* ── Fan Mode Buttons ── */
.mode-button {
    font-family: 'Inter', sans-serif;
    font-size: 15px;
    font-weight: 600;
    border-radius: 14px;
    padding: 18px 28px;
    min-width: 140px;
    border: 2px solid transparent;
    transition: all 200ms ease;
}
.mode-button-silent {
    background: rgba(52,211,153,0.12);
    color: #34d399;
    border-color: rgba(52,211,153,0.3);
}
.mode-button-silent:hover,
.mode-button-silent.active {
    background: rgba(52,211,153,0.25);
    border-color: #34d399;
    box-shadow: 0 0 20px rgba(52,211,153,0.3);
}
.mode-button-balanced {
    background: rgba(251,191,36,0.12);
    color: #fbbf24;
    border-color: rgba(251,191,36,0.3);
}
.mode-button-balanced:hover,
.mode-button-balanced.active {
    background: rgba(251,191,36,0.25);
    border-color: #fbbf24;
    box-shadow: 0 0 20px rgba(251,191,36,0.3);
}
.mode-button-turbo {
    background: rgba(239,68,68,0.12);
    color: #ef4444;
    border-color: rgba(239,68,68,0.3);
}
.mode-button-turbo:hover,
.mode-button-turbo.active {
    background: rgba(239,68,68,0.25);
    border-color: #ef4444;
    box-shadow: 0 0 20px rgba(239,68,68,0.3);
}

/* ── Status Badge ── */
.status-badge {
    border-radius: 999px;
    padding: 4px 14px;
    font-size: 12px;
    font-weight: 600;
    font-family: 'Inter', sans-serif;
}
.badge-silent    { background: rgba(52,211,153,0.2);  color: #34d399; }
.badge-balanced  { background: rgba(251,191,36,0.2);  color: #fbbf24; }
.badge-turbo     { background: rgba(239,68,68,0.2);   color: #ef4444; }
.badge-auto      { background: rgba(99,102,241,0.2);  color: #a5b4fc; }
.badge-unknown   { background: rgba(107,114,128,0.2); color: #9ca3af; }

/* ── Sliders ── */
scale trough {
    background: rgba(255,255,255,0.1);
    border-radius: 4px;
}
scale trough highlight {
    background: linear-gradient(90deg, #6366f1, #a5b4fc);
    border-radius: 4px;
}
scale slider {
    background: #a5b4fc;
    border-radius: 999px;
    min-width: 18px;
    min-height: 18px;
    box-shadow: 0 2px 8px rgba(99,102,241,0.5);
}

/* ── Toggle Switch ── */
switch {
    background: rgba(255,255,255,0.1);
    border-radius: 999px;
    min-width: 48px;
    min-height: 26px;
}
switch:checked {
    background: #6366f1;
}
switch slider {
    background: white;
    border-radius: 999px;
}

/* ── Warning Banner ── */
.warning-bar {
    background: rgba(251,191,36,0.12);
    border: 1px solid rgba(251,191,36,0.3);
    border-radius: 10px;
    padding: 12px 16px;
    color: #fbbf24;
    font-size: 13px;
}
.error-bar {
    background: rgba(239,68,68,0.12);
    border: 1px solid rgba(239,68,68,0.3);
    border-radius: 10px;
    padding: 12px 16px;
    color: #f87171;
    font-size: 13px;
}

/* ── Section Label ── */
.section-label {
    font-family: 'Inter', sans-serif;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 1px;
    color: #6366f1;
    text-transform: uppercase;
    margin-bottom: 4px;
}

/* ── Progress Bar (RPM) ── */
progressbar trough {
    background: rgba(255,255,255,0.08);
    border-radius: 999px;
    min-height: 8px;
}
progressbar progress {
    background: linear-gradient(90deg, #6366f1, #818cf8);
    border-radius: 999px;
}

/* ── Separator ── */
separator {
    background: rgba(255,255,255,0.06);
}
"""


# ─── Helper Widgets ──────────────────────────────────────────────────────────

def make_label(text, css_class=None, wrap=False, xalign=0.0):
    lbl = Gtk.Label(label=text, xalign=xalign)
    if css_class:
        for c in css_class.split():
            lbl.add_css_class(c)
    if wrap:
        lbl.set_wrap(True)
        lbl.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    return lbl


def make_card(child_widget, extra_classes=""):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    box.add_css_class("card")
    for c in extra_classes.split():
        box.add_css_class(c)
    box.append(child_widget)
    return box


# ─── Temp Gauge Widget ────────────────────────────────────────────────────────

class TempGaugeCard(Gtk.Box):
    def __init__(self, title: str, icon: str):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("card")
        self.set_hexpand(True)

        # Title
        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        icon_lbl = make_label(icon)
        title_lbl = make_label(title.upper(), css_class="card-title")
        title_box.append(icon_lbl)
        title_box.append(title_lbl)
        self.append(title_box)

        # Value row
        val_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        val_box.set_valign(Gtk.Align.CENTER)
        self._value_lbl = make_label("--", css_class="card-value temp-cool")
        unit_lbl = make_label("°C", css_class="card-unit")
        unit_lbl.set_valign(Gtk.Align.END)
        unit_lbl.set_margin_bottom(10)
        val_box.append(self._value_lbl)
        val_box.append(unit_lbl)
        self.append(val_box)

        # Progress bar
        self._bar = Gtk.ProgressBar()
        self._bar.set_fraction(0.0)
        self.append(self._bar)

    def update(self, temp: float | None):
        if temp is None:
            self._value_lbl.set_text("--")
            self._bar.set_fraction(0.0)
            return

        self._value_lbl.set_text(str(int(temp)))
        fraction = max(0.0, min(1.0, temp / 100.0))
        self._bar.set_fraction(fraction)

        # Remove all temp color classes
        for cls in ["temp-cool", "temp-warm", "temp-hot", "temp-turbo"]:
            self._value_lbl.remove_css_class(cls)

        if temp < 50:
            self._value_lbl.add_css_class("temp-cool")
        elif temp < 70:
            self._value_lbl.add_css_class("temp-warm")
        elif temp < 85:
            self._value_lbl.add_css_class("temp-hot")
        else:
            self._value_lbl.add_css_class("temp-turbo")


# ─── RPM Card Widget ─────────────────────────────────────────────────────────

class FanRpmCard(Gtk.Box):
    MAX_RPM = 5500  # Approximate max for ASUS TUF F15

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add_css_class("card")
        self.set_hexpand(True)

        # Title
        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title_box.append(make_label("🌀"))
        title_box.append(make_label("FAN SPEED", css_class="card-title"))
        self.append(title_box)

        # RPM values
        self._fans_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.append(self._fans_box)

        # Default "no data" label
        self._no_data = make_label("Tidak ada sensor kipas terdeteksi", css_class="card-unit")
        self._fans_box.append(self._no_data)

        self._fan_rows = []

    def _ensure_fan_rows(self, count):
        while len(self._fan_rows) < count:
            i = len(self._fan_rows)
            row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            name_lbl = make_label(f"Fan {i+1}", css_class="card-unit")
            name_lbl.set_hexpand(True)
            rpm_lbl = make_label("-- RPM", css_class="card-value")
            rpm_lbl.set_font_size = True
            rpm_lbl.add_css_class("temp-cool")
            # Smaller font for RPM
            rpm_lbl.remove_css_class("card-value")
            rpm_lbl.add_css_class("card-unit")

            # Make rpm bigger but not huge
            attrs = Pango.AttrList()
            attrs.insert(Pango.attr_size_new(16 * 1024))
            attrs.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
            rpm_lbl.set_attributes(attrs)
            rpm_lbl.add_css_class("temp-cool")

            hbox.append(name_lbl)
            hbox.append(rpm_lbl)
            bar = Gtk.ProgressBar()
            bar.set_fraction(0.0)
            row.append(hbox)
            row.append(bar)
            self._fan_rows.append((rpm_lbl, bar))
            self._fans_box.append(row)

    def update(self, rpms: list[int]):
        # Clear no-data label
        if self._no_data.get_parent():
            self._fans_box.remove(self._no_data)

        if not rpms:
            if not self._no_data.get_parent():
                self._fans_box.append(self._no_data)
            return

        self._ensure_fan_rows(len(rpms))
        for i, rpm in enumerate(rpms):
            rpm_lbl, bar = self._fan_rows[i]
            rpm_lbl.set_text(f"{rpm:,} RPM")
            fraction = max(0.0, min(1.0, rpm / self.MAX_RPM))
            bar.set_fraction(fraction)


# ─── Dashboard Tab ────────────────────────────────────────────────────────────

class DashboardTab(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.set_margin_top(20)
        self.set_margin_bottom(20)
        self.set_margin_start(20)
        self.set_margin_end(20)

        # Status row
        status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        status_row.set_valign(Gtk.Align.CENTER)
        status_lbl = make_label("Mode Aktif:", css_class="card-unit")
        self._status_badge = make_label("Balanced", css_class="status-badge badge-balanced")
        self._auto_badge = make_label("AUTO", css_class="status-badge badge-auto")
        self._auto_badge.set_visible(False)
        status_row.append(status_lbl)
        status_row.append(self._status_badge)
        status_row.append(self._auto_badge)
        self.append(status_row)

        # Temp gauges row
        gauges_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._cpu_gauge = TempGaugeCard("CPU", "🔥")
        self._gpu_gauge = TempGaugeCard("GPU", "⚡")
        gauges_row.append(self._cpu_gauge)
        gauges_row.append(self._gpu_gauge)
        self.append(gauges_row)

        # Fan RPM card
        self._fan_card = FanRpmCard()
        self.append(self._fan_card)

    def update_data(self, data: dict, auto_active: bool):
        cpu_temp = data.get("cpu_temp")
        gpu_temp = data.get("gpu_temp")
        rpms = data.get("fan_rpms", [])
        mode = data.get("mode", "unknown")

        self._cpu_gauge.update(cpu_temp)
        self._gpu_gauge.update(gpu_temp)
        self._fan_card.update(rpms)

        # Update status badge
        for cls in ["badge-silent", "badge-balanced", "badge-turbo", "badge-unknown"]:
            self._status_badge.remove_css_class(cls)
        self._status_badge.add_css_class(f"badge-{mode}")

        mode_labels = {"silent": "🟢 Silent", "balanced": "🟡 Balanced", "turbo": "🔴 Turbo"}
        self._status_badge.set_text(mode_labels.get(mode, f"❓ {mode.capitalize()}"))
        self._auto_badge.set_visible(auto_active)


# ─── Fan Mode Tab ─────────────────────────────────────────────────────────────

class FanModeTab(Gtk.Box):
    def __init__(self, on_mode_selected):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        self.set_margin_top(30)
        self.set_margin_bottom(30)
        self.set_margin_start(30)
        self.set_margin_end(30)
        self._on_mode_selected = on_mode_selected
        self._active_mode = None
        self._buttons = {}

        # Header
        header = make_label("Pilih Mode Kipas", css_class="section-label")
        self.append(header)

        desc = make_label(
            "Pilih mode performa kipas secara manual. Mode ini langsung aktif via kernel.",
            wrap=True, css_class="card-unit"
        )
        self.append(desc)

        # Buttons grid
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        btn_row.set_homogeneous(True)

        modes = [
            ("silent", "🌙", "Silent", "Tenang & hemat daya\nFan kecepatan rendah\nCocok untuk browsing"),
            ("balanced", "⚡", "Balanced", "Performa & suhu seimbang\nFan kecepatan sedang\nCocok untuk kerja harian"),
            ("turbo", "🔥", "Turbo", "Performa maksimal\nFan kecepatan tinggi\nCocok untuk gaming"),
        ]
        for mode_id, icon, label, desc_text in modes:
            card = self._make_mode_card(mode_id, icon, label, desc_text)
            btn_row.append(card)
            self._buttons[mode_id] = card

        self.append(btn_row)

        # Warning
        warn = make_label(
            "⚠️  Mengganti mode secara manual akan menonaktifkan Auto Fan Curve.",
            css_class="warning-bar", wrap=True
        )
        self.append(warn)

    def _make_mode_card(self, mode_id, icon, label, desc):
        outer = Gtk.Button()
        outer.add_css_class(f"mode-button mode-button-{mode_id}")
        outer.connect("clicked", self._on_btn_clicked, mode_id)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.set_halign(Gtk.Align.CENTER)

        icon_lbl = Gtk.Label(label=icon)
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_size_new(32 * 1024))
        icon_lbl.set_attributes(attrs)

        name_lbl = Gtk.Label(label=label)
        name_lbl.add_css_class(f"mode-button")
        attrs2 = Pango.AttrList()
        attrs2.insert(Pango.attr_size_new(15 * 1024))
        attrs2.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
        name_lbl.set_attributes(attrs2)

        desc_lbl = Gtk.Label(label=desc)
        desc_lbl.set_justify(Gtk.Justification.CENTER)
        attrs3 = Pango.AttrList()
        attrs3.insert(Pango.attr_size_new(11 * 1024))
        desc_lbl.set_attributes(attrs3)
        desc_lbl.add_css_class("card-unit")

        inner.append(icon_lbl)
        inner.append(name_lbl)
        inner.append(desc_lbl)
        outer.set_child(inner)
        return outer

    def _on_btn_clicked(self, btn, mode_id):
        self._on_mode_selected(mode_id)
        self.set_active_mode(mode_id)

    def set_active_mode(self, mode: str):
        self._active_mode = mode
        for m, btn in self._buttons.items():
            if m == mode:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")


# ─── Auto Curve Tab ───────────────────────────────────────────────────────────

class AutoCurveTab(Gtk.Box):
    def __init__(self, config: dict, on_config_changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.set_margin_top(24)
        self.set_margin_bottom(24)
        self.set_margin_start(24)
        self.set_margin_end(24)

        self._config = config
        self._on_config_changed = on_config_changed
        thresholds = config.get("thresholds", {})

        # Enable toggle
        toggle_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        toggle_box.add_css_class("card")
        toggle_lbl_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        toggle_lbl_box.set_hexpand(True)
        toggle_lbl_box.append(make_label("Auto Fan Curve", css_class="section-label"))
        toggle_lbl_box.append(make_label(
            "Otomatis ganti mode berdasarkan suhu CPU/GPU.",
            css_class="card-unit", wrap=True
        ))
        toggle_box.append(toggle_lbl_box)
        self._auto_switch = Gtk.Switch()
        self._auto_switch.set_active(config.get("auto_mode", False))
        self._auto_switch.set_valign(Gtk.Align.CENTER)
        self._auto_switch.connect("notify::active", self._on_toggle)
        toggle_box.append(self._auto_switch)
        self.append(toggle_box)

        # Threshold sliders
        sliders_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        sliders_card.add_css_class("card")

        sliders_card.append(make_label("Atur Threshold Suhu", css_class="section-label"))

        diagram = make_label(
            "🌙 Silent  ──[slider 1]──  ⚡ Balanced  ──[slider 2]──  🔥 Turbo",
            css_class="card-unit", xalign=0.5
        )
        sliders_card.append(diagram)

        # Silent max
        self._silent_max_lbl = make_label(
            f"🌙 Silent sampai: {thresholds.get('silent_max', 50)}°C",
            css_class="card-unit"
        )
        sliders_card.append(self._silent_max_lbl)
        self._silent_slider = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 30, 90, 1
        )
        self._silent_slider.set_value(thresholds.get("silent_max", 50))
        self._silent_slider.set_hexpand(True)
        self._silent_slider.set_draw_value(False)
        self._silent_slider.connect("value-changed", self._on_silent_changed)
        sliders_card.append(self._silent_slider)

        sliders_card.append(Gtk.Separator())

        # Balanced max
        self._balanced_max_lbl = make_label(
            f"⚡ Balanced sampai: {thresholds.get('balanced_max', 75)}°C",
            css_class="card-unit"
        )
        sliders_card.append(self._balanced_max_lbl)
        self._balanced_slider = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, 40, 100, 1
        )
        self._balanced_slider.set_value(thresholds.get("balanced_max", 75))
        self._balanced_slider.set_hexpand(True)
        self._balanced_slider.set_draw_value(False)
        self._balanced_slider.connect("value-changed", self._on_balanced_changed)
        sliders_card.append(self._balanced_slider)

        sliders_card.append(make_label(
            "🔥 Di atas threshold kedua → Turbo otomatis",
            css_class="card-unit"
        ))

        self.append(sliders_card)

        # Apply button
        apply_btn = Gtk.Button(label="💾  Simpan & Aktifkan")
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._on_apply)
        self.append(apply_btn)

        # Status label
        self._status_lbl = make_label("", css_class="card-unit", xalign=0.5)
        self.append(self._status_lbl)

    def _on_toggle(self, sw, _):
        self._config["auto_mode"] = sw.get_active()
        self._on_config_changed(self._config)

    def _on_silent_changed(self, slider):
        val = int(slider.get_value())
        self._silent_max_lbl.set_text(f"🌙 Silent sampai: {val}°C")
        # Ensure balanced max > silent max
        if self._balanced_slider.get_value() <= val:
            self._balanced_slider.set_value(val + 5)

    def _on_balanced_changed(self, slider):
        val = int(slider.get_value())
        self._balanced_max_lbl.set_text(f"⚡ Balanced sampai: {val}°C")

    def _on_apply(self, btn):
        silent_max = int(self._silent_slider.get_value())
        balanced_max = int(self._balanced_slider.get_value())
        if balanced_max <= silent_max:
            self._status_lbl.set_text("⚠️ Balanced threshold harus lebih tinggi dari Silent!")
            return

        self._config["thresholds"]["silent_max"] = silent_max
        self._config["thresholds"]["balanced_max"] = balanced_max
        self._on_config_changed(self._config)
        self._status_lbl.set_text("✅ Tersimpan! Auto curve aktif.")
        GLib.timeout_add(3000, lambda: self._status_lbl.set_text("") or False)

    def get_auto_active(self):
        return self._auto_switch.get_active()


# ─── Settings Tab ─────────────────────────────────────────────────────────────

class SettingsTab(Gtk.Box):
    def __init__(self, config: dict, on_config_changed, compat: dict):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.set_margin_top(24)
        self.set_margin_bottom(24)
        self.set_margin_start(24)
        self.set_margin_end(24)

        self._config = config
        self._on_config_changed = on_config_changed

        # System info card
        info_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        info_card.add_css_class("card")
        info_card.append(make_label("Informasi Sistem", css_class="section-label"))

        import platform
        kernel = platform.release()
        info_card.append(make_label(f"Kernel: {kernel}", css_class="card-unit"))

        try:
            import subprocess
            module_out = subprocess.check_output(["lsmod"], text=True)
            asus_loaded = "asus_nb_wmi" in module_out or "asus-nb-wmi" in module_out.replace("_", "-")
        except:
            asus_loaded = False

        status_icon = "✅" if asus_loaded else "❌"
        info_card.append(make_label(
            f"{status_icon} asus-nb-wmi kernel module {'aktif' if asus_loaded else 'tidak aktif'}",
            css_class="card-unit"
        ))

        sysfs_ok = is_thermal_policy_available()
        status_icon2 = "✅" if sysfs_ok else "❌"
        info_card.append(make_label(
            f"{status_icon2} Thermal policy sysfs {'tersedia' if sysfs_ok else 'tidak tersedia'}",
            css_class="card-unit"
        ))
        self.append(info_card)

        # Compatibility warnings
        if not compat["ok"] or compat["warnings"]:
            warn_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            css = "error-bar" if not compat["ok"] else "warning-bar"
            warn_card.add_css_class(css)
            for issue in compat["issues"] + compat["warnings"]:
                warn_card.append(make_label(issue, wrap=True))
            self.append(warn_card)

        # Poll interval
        poll_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        poll_card.add_css_class("card")
        poll_card.append(make_label("Interval Polling Auto-Curve", css_class="section-label"))

        poll_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        poll_row.set_hexpand(True)
        self._poll_lbl = make_label(
            f"Cek suhu setiap: {config.get('poll_interval', 5)} detik",
            css_class="card-unit"
        )
        self._poll_lbl.set_hexpand(True)
        poll_row.append(self._poll_lbl)
        poll_spin = Gtk.SpinButton.new_with_range(1, 60, 1)
        poll_spin.set_value(config.get("poll_interval", 5))
        poll_spin.connect("value-changed", self._on_poll_changed)
        poll_row.append(poll_spin)
        poll_card.append(poll_row)
        self.append(poll_card)

        # Commands help
        cmd_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        cmd_card.add_css_class("card")
        cmd_card.append(make_label("Perintah Manual (Terminal)", css_class="section-label"))
        commands = [
            ("Cek mode aktif:", "cat /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"),
            ("Silent mode:", "echo 2 | sudo tee /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"),
            ("Balanced mode:", "echo 0 | sudo tee /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"),
            ("Turbo mode:", "echo 1 | sudo tee /sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"),
        ]
        for label_txt, cmd_txt in commands:
            cmd_card.append(make_label(label_txt, css_class="card-unit"))
            cmd_lbl = make_label(cmd_txt, css_class="card-unit")
            cmd_lbl.set_selectable(True)
            attrs = Pango.AttrList()
            attrs.insert(Pango.attr_family_new("Monospace"))
            attrs.insert(Pango.attr_size_new(11 * 1024))
            cmd_lbl.set_attributes(attrs)
            cmd_lbl.set_margin_bottom(6)
            cmd_card.append(cmd_lbl)
        self.append(cmd_card)

        # About
        about_lbl = make_label(
            "ASUS TUF Fan Control v1.0 — for Linux Mint\n"
            "Menggunakan asus-nb-wmi kernel module\n"
            "by Antigravity AI",
            css_class="card-unit", xalign=0.5, wrap=True
        )
        self.append(about_lbl)

    def _on_poll_changed(self, spin):
        val = int(spin.get_value())
        self._poll_lbl.set_text(f"Cek suhu setiap: {val} detik")
        self._config["poll_interval"] = val
        self._on_config_changed(self._config)


# ─── Main Window ─────────────────────────────────────────────────────────────

class FanControlWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="ASUS TUF Fan Control")
        self.set_default_size(700, 560)
        self.set_resizable(True)

        self._config = load_config()
        self._compat = check_system_compatibility()
        self._current_mode = get_current_mode_name()
        self._polling = True

        # Root layout
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_content(root)

        # Header bar
        header = Adw.HeaderBar()
        header.set_title_widget(Gtk.Label(label="ASUS TUF Fan Control"))
        root.append(header)

        # Tab view
        self._tab_view = Adw.TabView()
        tab_bar = Adw.TabBar()
        tab_bar.set_view(self._tab_view)
        root.append(tab_bar)

        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_child(self._tab_view)
        root.append(scroll)

        # Build tabs
        self._dashboard = DashboardTab()
        self._mode_tab = FanModeTab(self._on_mode_selected)
        self._curve_tab = AutoCurveTab(self._config, self._on_config_changed)
        self._settings_tab = SettingsTab(self._config, self._on_config_changed, self._compat)

        tabs = [
            ("📊  Dashboard", self._dashboard),
            ("🌀  Fan Mode", self._mode_tab),
            ("📈  Auto Curve", self._curve_tab),
            ("⚙️  Pengaturan", self._settings_tab),
        ]
        for title, widget in tabs:
            page = self._tab_view.append(widget)
            page.set_title(title)

        # Init mode display
        self._mode_tab.set_active_mode(self._current_mode)

        # Start polling for sensor data
        GLib.timeout_add(2000, self._poll_sensors)

        # Show compatibility warning if issues
        if not self._compat["ok"]:
            self._show_compat_dialog()

    def _show_compat_dialog(self):
        issues = "\n\n".join(self._compat["issues"])
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading="⚠️ Masalah Kompatibilitas",
            body=f"Beberapa fungsi mungkin tidak tersedia:\n\n{issues}\n\n"
                 f"Pastikan kernel module asus-nb-wmi aktif dengan:\n"
                 f"sudo modprobe asus-nb-wmi"
        )
        dialog.add_response("ok", "Mengerti")
        dialog.present()

    def _poll_sensors(self):
        if not self._polling:
            return False

        def fetch():
            return get_all_sensor_data()

        def update(data):
            auto_active = self._curve_tab.get_auto_active()
            self._dashboard.update_data(data, auto_active)
            current = data.get("mode", "unknown")
            if current != self._current_mode:
                self._current_mode = current
                self._mode_tab.set_active_mode(current)
            return False

        # Fetch in thread, update in main thread
        def thread_fn():
            data = fetch()
            GLib.idle_add(update, data)

        threading.Thread(target=thread_fn, daemon=True).start()

        GLib.timeout_add(3000, self._poll_sensors)
        return False

    def _on_mode_selected(self, mode: str):
        # Disable auto mode when manually selecting
        if self._config.get("auto_mode"):
            self._config["auto_mode"] = False
            save_config(self._config)

        def do_set():
            set_fan_mode(mode)

        threading.Thread(target=do_set, daemon=True).start()
        self._mode_tab.set_active_mode(mode)

    def _on_config_changed(self, cfg: dict):
        self._config = cfg
        save_config(cfg)

    def do_close_request(self):
        self._polling = False
        return False


# ─── Application ─────────────────────────────────────────────────────────────

class FanControlApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="id.fancontrol.asus.tuf")

    def do_activate(self):
        win = FanControlWindow(self)
        win.present()


def main():
    # Load CSS
    provider = Gtk.CssProvider()
    provider.load_from_data(APP_CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    app = FanControlApp()
    app.run(sys.argv)


if __name__ == "__main__":
    main()
