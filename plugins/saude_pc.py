"""
PC health: battery, disk space, temperature, top RAM processes, with alerts when thresholds crossed.
Integrates with project routines for health checks.
"""

import psutil
from datetime import datetime

PLUGIN = {
    "name": "saude_pc",
    "description": (
        "Monitor PC health: battery level, disk space, CPU/GPU temperature, top RAM processes. "
        "Set alerts for low battery, full disk, overheating. Use in daily routine. "
        "Say 'PC health', 'battery status', 'disk space', 'temperature', 'top processes', "
        "or 'alert me if disk is > 90%'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to check: 'full_report', 'battery', 'disk', 'temperature', 'processes', 'set_alert'."
            },
            "threshold": {
                "type": "STRING",
                "description": "Alert threshold: 'battery < 20', 'disk > 90', 'temperature > 80' (for set_alert)."
            },
        },
        "required": ["action"],
    },
}


def _get_battery_status() -> str:
    """Get battery info."""
    try:
        battery = psutil.sensors_battery()
        if battery is None:
            return "No battery (likely desktop)"
        
        percent = battery.percent
        plugged = "🔌 Plugged" if battery.power_plugged else "🔋 On battery"
        
        icon = "🟢" if percent > 50 else "🟡" if percent > 20 else "🔴"
        return f"{icon} {plugged}: {percent}%"
    except Exception as e:
        return f"Error: {e}"


def _get_disk_status() -> str:
    """Get disk space info."""
    try:
        disk = psutil.disk_usage("/")
        percent = disk.percent
        used_gb = disk.used / (1024**3)
        total_gb = disk.total / (1024**3)
        
        icon = "🟢" if percent < 80 else "🟡" if percent < 90 else "🔴"
        return f"{icon} Disk: {used_gb:.1f}/{total_gb:.1f} GB ({percent}%)"
    except Exception as e:
        return f"Error: {e}"


def _get_temperature() -> str:
    """Get CPU and GPU temperature."""
    try:
        temps = psutil.sensors_temperatures()
        if not temps:
            return "No temperature sensors available"
        
        result = ""
        for name, entries in temps.items():
            if entries:
                temp = entries[0].current
                icon = "🟢" if temp < 60 else "🟡" if temp < 80 else "🔴"
                result += f"{icon} {name}: {temp}°C\n"
        
        return result.strip() if result else "No temperature data"
    except Exception as e:
        return f"Error: {e}"


def _get_top_processes(n: int = 5) -> str:
    """Get top N processes by RAM usage."""
    try:
        processes = []
        for proc in psutil.process_iter(["pid", "name", "memory_percent"]):
            try:
                processes.append((proc.info["name"], proc.info["memory_percent"]))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        processes.sort(key=lambda x: x[1], reverse=True)
        
        result = "📊 Top processes by RAM:\n"
        for name, mem_pct in processes[:n]:
            result += f"  • {name}: {mem_pct:.1f}%\n"
        
        return result
    except Exception as e:
        return f"Error: {e}"


def _full_report() -> str:
    """Generate full health report."""
    return (
        "🏥 PC Health Report:\n\n" +
        _get_battery_status() + "\n" +
        _get_disk_status() + "\n\n" +
        _get_temperature() + "\n\n" +
        _get_top_processes(3)
    )


def _set_health_alert(threshold: str) -> str:
    """Set a health alert (integrates with routines)."""
    if not threshold:
        return "Need threshold (e.g., 'battery < 20', 'disk > 90')"
    
    try:
        from memory.config_manager import get_plugin_config, save_plugin_config
        
        config = get_plugin_config("saude_pc")
        alerts = config.get("alerts", {})
        
        # Parse threshold
        parts = threshold.strip().lower().split()
        if len(parts) < 3:
            return "Format: 'battery < 20', 'disk > 90', 'temperature > 80'"
        
        metric = parts[0]  # battery, disk, temperature
        condition = parts[1]  # <, >, =
        try:
            value = float(parts[2])
        except ValueError:
            return f"Invalid threshold: {parts[2]}"
        
        alerts[f"{metric}_{condition}"] = {"metric": metric, "condition": condition, "value": value}
        config["alerts"] = alerts
        save_plugin_config("saude_pc", config)
        
        return f"✓ Alert set: {metric} {condition} {value}"
    except Exception as e:
        return f"Error setting alert: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute PC health command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "full_report").lower()
        threshold = parameters.get("threshold", "").strip()
        
        if action == "full_report":
            result = _full_report()
        elif action == "battery":
            result = _get_battery_status()
        elif action == "disk":
            result = _get_disk_status()
        elif action == "temperature":
            result = _get_temperature()
        elif action == "processes":
            result = _get_top_processes()
        elif action == "set_alert":
            result = _set_health_alert(threshold)
        else:
            return outcome.failed("saude_pc", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("saude_pc", action=action)
    
    except Exception as e:
        return outcome.failed("saude_pc", str(e))
