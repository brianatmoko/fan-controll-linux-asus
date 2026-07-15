#!/usr/bin/env python3
"""
ASUS TUF F15 Fan Control Backend
Handles: temperature reading, fan RPM, thermal policy control, auto-curve daemon.
"""

import os
import json
import time
import glob
import subprocess
import threading
import logging
from pathlib import Path
from typing import Optional, Callable

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("asus-fan-backend")

# ─── Constants ───────────────────────────────────────────────────────────────
THERMAL_POLICY_PATH = "/sys/devices/platform/asus-nb-wmi/throttle_thermal_policy"
HWMON_BASE = "/sys/class/hwmon"
CONFIG_DIR = Path.home() / ".config" / "asus-fan-control"
CONFIG_FILE = CONFIG_DIR / "config.json"

MODES = {
    "balanced": 0,
    "turbo": 1,
    "silent": 2,
}
MODE_NAMES = {v: k for k, v in MODES.items()}

DEFAULT_CONFIG = {
    "auto_mode": False,
    "thresholds": {
        "silent_max": 50,    # °C — Below this → Silent
        "balanced_max": 75,  # °C — Between silent_max and this → Balanced
        # Above balanced_max → Turbo
    },
    "poll_interval": 5,      # seconds
    "current_mode": "balanced",
    "start_minimized": False,
    "autostart": False,
}


# ─── Config ───────────────────────────────────────────────────────────────────

def load_config() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE) as f:
                cfg = json.load(f)
            # Merge missing keys from default
            for k, v in DEFAULT_CONFIG.items():
                cfg.setdefault(k, v)
            return cfg
        except Exception as e:
            log.warning(f"Config load error: {e}, using defaults")
    return dict(DEFAULT_CONFIG)


def save_config(cfg: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)
    log.info("Config saved.")


# ─── Thermal Policy ───────────────────────────────────────────────────────────

def is_thermal_policy_available() -> bool:
    return os.path.exists(THERMAL_POLICY_PATH)


def read_thermal_policy() -> Optional[int]:
    if not is_thermal_policy_available():
        return None
    try:
        with open(THERMAL_POLICY_PATH) as f:
            return int(f.read().strip())
    except Exception as e:
        log.error(f"Failed to read thermal policy: {e}")
        return None


def write_thermal_policy(mode_value: int) -> bool:
    """Write thermal policy using pkexec/sudo for privilege escalation."""
    if not is_thermal_policy_available():
        log.error("Thermal policy sysfs not available (asus-nb-wmi not loaded?)")
        return False
    try:
        # Try direct write first (works if polkit rule is installed)
        cmd = ["pkexec", "tee", THERMAL_POLICY_PATH]
        result = subprocess.run(
            cmd,
            input=str(mode_value),
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            log.info(f"Thermal policy set to {mode_value} ({MODE_NAMES.get(mode_value, '?')})")
            return True

        # Fallback: try sudo (for terminal usage)
        cmd2 = ["sudo", "tee", THERMAL_POLICY_PATH]
        result2 = subprocess.run(
            cmd2,
            input=str(mode_value),
            capture_output=True,
            text=True,
            timeout=10
        )
        if result2.returncode == 0:
            log.info(f"Thermal policy set via sudo to {mode_value}")
            return True

        log.error(f"Failed to write thermal policy: {result.stderr}")
        return False
    except subprocess.TimeoutExpired:
        log.error("Timeout writing thermal policy")
        return False
    except Exception as e:
        log.error(f"Error writing thermal policy: {e}")
        return False


def set_fan_mode(mode_name: str) -> bool:
    """Set fan mode by name: 'silent', 'balanced', or 'turbo'."""
    val = MODES.get(mode_name.lower())
    if val is None:
        log.error(f"Unknown mode: {mode_name}")
        return False
    return write_thermal_policy(val)


def get_current_mode_name() -> str:
    val = read_thermal_policy()
    if val is None:
        return "unknown"
    return MODE_NAMES.get(val, "unknown")


# ─── Hardware Sensors ─────────────────────────────────────────────────────────

def _find_hwmon_sensors() -> dict:
    """
    Scan /sys/class/hwmon/* and return a dict with:
      { 'cpu_temp': <path or None>, 'gpu_temp': <path or None>, 'fan_rpms': [paths] }
    """
    result = {"cpu_temp": None, "gpu_temp": None, "fan_rpms": []}

    for hwmon_dir in glob.glob(f"{HWMON_BASE}/hwmon*"):
        name_file = os.path.join(hwmon_dir, "name")
        if not os.path.exists(name_file):
            continue
        try:
            name = open(name_file).read().strip().lower()
        except:
            continue

        # CPU temperature — look for coretemp, k10temp, asus ISA
        if name in ("coretemp", "k10temp", "asus", "acpitz") and result["cpu_temp"] is None:
            # Find highest temp input (package temp preferred)
            candidates = sorted(glob.glob(f"{hwmon_dir}/temp*_input"))
            for c in candidates:
                label_file = c.replace("_input", "_label")
                label = ""
                if os.path.exists(label_file):
                    label = open(label_file).read().strip().lower()
                if "package" in label or "tdie" in label or result["cpu_temp"] is None:
                    result["cpu_temp"] = c
                    if "package" in label or "tdie" in label:
                        break  # Prefer package temp

        # GPU temperature — nvidia or amdgpu
        if name in ("nouveau", "amdgpu", "nvidia") and result["gpu_temp"] is None:
            candidates = glob.glob(f"{hwmon_dir}/temp1_input")
            if candidates:
                result["gpu_temp"] = candidates[0]

        # Fan RPMs
        fan_inputs = glob.glob(f"{hwmon_dir}/fan*_input")
        result["fan_rpms"].extend(fan_inputs)

    return result


_cached_sensors = None


def _get_sensors():
    global _cached_sensors
    if _cached_sensors is None:
        _cached_sensors = _find_hwmon_sensors()
    return _cached_sensors


def _read_sysfs_int(path: str, divisor: int = 1) -> Optional[float]:
    try:
        val = int(open(path).read().strip())
        return val / divisor
    except:
        return None


def get_cpu_temp() -> Optional[float]:
    """Return CPU temperature in °C."""
    sensors = _get_sensors()
    if sensors["cpu_temp"]:
        val = _read_sysfs_int(sensors["cpu_temp"], divisor=1000)
        if val is not None:
            return round(val, 1)

    # Fallback: parse `sensors` command output
    try:
        out = subprocess.check_output(["sensors", "-j"], text=True, timeout=3)
        data = json.loads(out)
        for chip_name, chip_data in data.items():
            for key, subdata in chip_data.items():
                if isinstance(subdata, dict):
                    for metric, val in subdata.items():
                        if "input" in metric and ("Package" in key or "Tdie" in key or "Core 0" in key):
                            if isinstance(val, (int, float)):
                                return round(float(val), 1)
    except:
        pass

    # Last fallback: acpitz
    try:
        for path in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
            t = _read_sysfs_int(path, 1000)
            if t and 20 < t < 120:
                return round(t, 1)
    except:
        pass

    return None


def get_gpu_temp() -> Optional[float]:
    """Return GPU temperature in °C."""
    sensors = _get_sensors()
    if sensors["gpu_temp"]:
        val = _read_sysfs_int(sensors["gpu_temp"], divisor=1000)
        if val is not None:
            return round(val, 1)

    # Fallback: nvidia-smi
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
            text=True, timeout=3
        )
        return round(float(out.strip()), 1)
    except:
        pass

    # Fallback: sensors -j for nouveau/amdgpu
    try:
        out = subprocess.check_output(["sensors", "-j"], text=True, timeout=3)
        data = json.loads(out)
        for chip_name, chip_data in data.items():
            if any(x in chip_name.lower() for x in ("nouveau", "amdgpu", "radeon")):
                for key, subdata in chip_data.items():
                    if isinstance(subdata, dict):
                        for metric, val in subdata.items():
                            if "input" in metric and isinstance(val, (int, float)):
                                return round(float(val), 1)
    except:
        pass

    return None


def get_fan_rpms() -> list[int]:
    """Return list of fan RPM readings."""
    sensors = _get_sensors()
    rpms = []
    for path in sensors["fan_rpms"]:
        val = _read_sysfs_int(path)
        if val is not None and val >= 0:
            rpms.append(int(val))

    if not rpms:
        # Fallback: sensors -j
        try:
            out = subprocess.check_output(["sensors", "-j"], text=True, timeout=3)
            data = json.loads(out)
            for chip_name, chip_data in data.items():
                for key, subdata in chip_data.items():
                    if isinstance(subdata, dict) and "fan" in key.lower():
                        for metric, val in subdata.items():
                            if "input" in metric and isinstance(val, (int, float)):
                                rpms.append(int(val))
        except:
            pass

    return rpms


def get_all_sensor_data() -> dict:
    """Return all sensor data in one call."""
    return {
        "cpu_temp": get_cpu_temp(),
        "gpu_temp": get_gpu_temp(),
        "fan_rpms": get_fan_rpms(),
        "mode": get_current_mode_name(),
        "mode_value": read_thermal_policy(),
    }


# ─── Auto-Curve Daemon ────────────────────────────────────────────────────────

class AutoCurveDaemon:
    """
    Background thread that monitors CPU/GPU temp and switches
    thermal policy automatically based on user-defined thresholds.
    """

    def __init__(self, config: dict, on_mode_change: Optional[Callable] = None):
        self.config = config
        self.on_mode_change = on_mode_change
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_mode = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="fan-daemon")
        self._thread.start()
        log.info("Auto-curve daemon started.")

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=10)
        log.info("Auto-curve daemon stopped.")

    def update_config(self, config: dict):
        self.config = config

    def _decide_mode(self, cpu_temp: Optional[float], gpu_temp: Optional[float]) -> str:
        thresholds = self.config.get("thresholds", DEFAULT_CONFIG["thresholds"])
        silent_max = thresholds.get("silent_max", 50)
        balanced_max = thresholds.get("balanced_max", 75)

        # Use the higher of CPU and GPU temp for decision
        temps = [t for t in [cpu_temp, gpu_temp] if t is not None]
        if not temps:
            return "balanced"  # Safe default
        max_temp = max(temps)

        if max_temp <= silent_max:
            return "silent"
        elif max_temp <= balanced_max:
            return "balanced"
        else:
            return "turbo"

    def _run(self):
        self._last_mode = get_current_mode_name()
        while not self._stop_event.is_set():
            try:
                # Reload config from disk to sync with GUI
                self.config = load_config()
                
                current_mode = get_current_mode_name()
                
                # Check for external mode change
                if current_mode != self._last_mode:
                    log.info(f"External mode change detected: {current_mode}")
                    self._last_mode = current_mode
                    
                    if self.on_mode_change:
                        self.on_mode_change(current_mode)
                    
                    # Notify desktop
                    titles = {"silent": "Silent Mode 🌙", "balanced": "Balanced Mode ⚡", "turbo": "Turbo Mode 🔥"}
                    icons = {"silent": "weather-clear-night", "balanced": "preferences-system-power", "turbo": "applications-games"}
                    try:
                        subprocess.run([
                            "notify-send",
                            "ASUS Fan Control",
                            titles.get(current_mode, f"Mode: {current_mode.capitalize()}"),
                            "-i", icons.get(current_mode, "preferences-system-power"),
                            "-h", "string:x-canonical-private-synchronous:asus-fan",
                            "-t", "2000"
                        ], check=False)
                    except:
                        pass

                if self.config.get("auto_mode", False):
                    cpu_t = get_cpu_temp()
                    gpu_t = get_gpu_temp()
                    target = self._decide_mode(cpu_t, gpu_t)

                    if target != self._last_mode:
                        log.info(f"Auto-curve: CPU={cpu_t}°C GPU={gpu_t}°C → switching to {target}")
                        success = set_fan_mode(target)
                        if success:
                            self._last_mode = target
                            if self.on_mode_change:
                                self.on_mode_change(target)
            except Exception as e:
                log.error(f"Daemon error: {e}")

            interval = self.config.get("poll_interval", 5)
            poll_time = interval if self.config.get("auto_mode", False) else 1.0
            self._stop_event.wait(poll_time)


# ─── Module check ─────────────────────────────────────────────────────────────

def check_system_compatibility() -> dict:
    """Check if all required components are available."""
    issues = []
    warnings = []

    # Check asus-nb-wmi sysfs
    if not is_thermal_policy_available():
        issues.append(
            "asus-nb-wmi thermal policy sysfs not found.\n"
            "Pastikan kernel module 'asus-nb-wmi' aktif:\n"
            "  sudo modprobe asus-nb-wmi"
        )

    # Check lm-sensors
    try:
        subprocess.run(["sensors", "--version"], capture_output=True, timeout=3)
    except FileNotFoundError:
        warnings.append(
            "lm-sensors tidak terinstall. Install dengan:\n"
            "  sudo apt install lm-sensors\n"
            "  sudo sensors-detect"
        )

    # Check sensors-detect was run
    if not glob.glob("/sys/class/hwmon/hwmon*"):
        warnings.append("Tidak ada hwmon device ditemukan. Jalankan: sudo sensors-detect")

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
    }


if __name__ == "__main__":
    print("=== ASUS Fan Control Backend Test ===")
    compat = check_system_compatibility()
    print(f"System OK: {compat['ok']}")
    for issue in compat["issues"]:
        print(f"[ERROR] {issue}")
    for warn in compat["warnings"]:
        print(f"[WARN] {warn}")

    print(f"\nCurrent mode: {get_current_mode_name()}")
    data = get_all_sensor_data()
    print(f"CPU Temp:  {data['cpu_temp']} °C")
    print(f"GPU Temp:  {data['gpu_temp']} °C")
    print(f"Fan RPMs:  {data['fan_rpms']}")
