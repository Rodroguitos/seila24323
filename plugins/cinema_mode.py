"""
Cinema Mode plugin — optimized environment for watching movies or streams.

Sets: dark mode, volume, brightness, closes notifications, disables screen saver.
"""

import subprocess
import sys
from pathlib import Path

PLUGIN = {
    "name": "cinema_mode",
    "description": (
        "Activate cinema mode: dim the lights, lower brightness slightly, mute notifications, "
        "and disable the screensaver for uninterrupted watching. "
        "Say 'cinema mode on', 'exit cinema mode', or 'is cinema on'. "
        "Works with lights configured in Smart Home plugin."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'on', 'off', 'status'."
            },
        },
        "required": ["action"],
    },
}

_CINEMA_STATE_FILE = Path.home() / ".cache" / "mark_cinema_mode"


def _get_state() -> bool:
    """Check if cinema mode is currently on."""
    return _CINEMA_STATE_FILE.exists()


def _set_state(enabled: bool) -> None:
    """Save cinema mode state."""
    _CINEMA_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if enabled:
        _CINEMA_STATE_FILE.touch()
    else:
        _CINEMA_STATE_FILE.unlink(missing_ok=True)


def _linux_brightness(level: int) -> str:
    """Set brightness on Linux (0-100)."""
    try:
        # Try brightnessctl first
        result = subprocess.run(
            ["brightnessctl", "set", f"{level}%"],
            capture_output=True,
            timeout=5,
        )
        if result.returncode == 0:
            return "brightness set"
        
        # Fallback to xrandr
        result = subprocess.run(
            ["xrandr", "--output", "HDMI-1", "--brightness", str(level / 100)],
            capture_output=True,
            timeout=5,
        )
        if result.returncode == 0:
            return "brightness set (via xrandr)"
    except Exception as e:
        return f"brightness error: {e}"
    
    return "brightness not available on this system"


def _notify_send(title: str, body: str) -> None:
    """Send a desktop notification (Linux)."""
    try:
        subprocess.run(
            ["notify-send", title, body],
            timeout=2,
        )
    except Exception:
        pass


def _activate_cinema() -> str:
    """Activate cinema mode."""
    messages = []
    
    # Set brightness lower (not too dark, leave some ambient)
    if sys.platform.startswith("linux"):
        msg = _linux_brightness(60)
        messages.append(msg)
    
    # Mute system notifications (this is a fallback; real DND needs systemd or gnome-shell)
    if sys.platform.startswith("linux"):
        try:
            subprocess.run(
                ["gsettings", "set", "org.gnome.desktop.notifications", "show-banners", "false"],
                capture_output=True,
                timeout=2,
            )
            messages.append("notifications suppressed")
        except Exception:
            pass
    
    # Disable screensaver (xset on Linux)
    if sys.platform.startswith("linux"):
        try:
            subprocess.run(
                ["xset", "s", "off", "dpms", "0", "0", "0"],
                capture_output=True,
                timeout=2,
            )
            messages.append("screensaver disabled")
        except Exception:
            pass
    
    # Try to control lights via smart_home if available
    try:
        from plugins.smart_home import _hue_control
        from memory.config_manager import get_plugin_config
        
        config = get_plugin_config("smart_home")
        bridge_ip = config.get("hue_bridge_ip", "").strip()
        api_key = config.get("hue_api_key", "").strip()
        
        if bridge_ip and api_key:
            # Try to find and dim any lights matching "living room" or "bedroom"
            for room in ["living room", "bedroom", "main"]:
                try:
                    result = _hue_control(bridge_ip, api_key, room, "dim", brightness=20)
                    if "not found" not in result.lower():
                        messages.append(f"dimmed {room} lights")
                        break
                except Exception:
                    pass
    except Exception:
        pass
    
    _set_state(True)
    _notify_send("🍿 Cinema Mode", "Enjoy your movie!")
    
    result = ", ".join(messages) if messages else "ready for cinema"
    return f"Cinema mode activated: {result}."


def _deactivate_cinema() -> str:
    """Deactivate cinema mode."""
    messages = []
    
    # Restore brightness to normal
    if sys.platform.startswith("linux"):
        msg = _linux_brightness(100)
        messages.append(msg)
    
    # Re-enable notifications
    if sys.platform.startswith("linux"):
        try:
            subprocess.run(
                ["gsettings", "set", "org.gnome.desktop.notifications", "show-banners", "true"],
                capture_output=True,
                timeout=2,
            )
            messages.append("notifications restored")
        except Exception:
            pass
    
    # Re-enable screensaver
    if sys.platform.startswith("linux"):
        try:
            subprocess.run(
                ["xset", "s", "on", "dpms", "300", "600", "900"],
                capture_output=True,
                timeout=2,
            )
            messages.append("screensaver enabled")
        except Exception:
            pass
    
    # Try to restore lights
    try:
        from plugins.smart_home import _hue_control
        from memory.config_manager import get_plugin_config
        
        config = get_plugin_config("smart_home")
        bridge_ip = config.get("hue_bridge_ip", "").strip()
        api_key = config.get("hue_api_key", "").strip()
        
        if bridge_ip and api_key:
            for room in ["living room", "bedroom", "main"]:
                try:
                    result = _hue_control(bridge_ip, api_key, room, "dim", brightness=80)
                    if "not found" not in result.lower():
                        messages.append(f"restored {room} lights")
                        break
                except Exception:
                    pass
    except Exception:
        pass
    
    _set_state(False)
    _notify_send("🏠 Cinema Mode Off", "Welcome back!")
    
    result = ", ".join(messages) if messages else "restored"
    return f"Cinema mode deactivated: {result}."


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute cinema mode command."""
    try:
        action = parameters.get("action", "").lower()
        
        if action == "on":
            return _activate_cinema()
        elif action == "off":
            return _deactivate_cinema()
        elif action == "status":
            if _get_state():
                return "Cinema mode is on."
            else:
                return "Cinema mode is off."
        else:
            return "Unknown action. Try 'on', 'off', or 'status'."
    
    except Exception as e:
        return f"Cinema mode error: {e}"
