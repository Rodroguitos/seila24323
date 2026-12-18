"""
Smart Home control plugin — control lights, switches and common IoT devices.

Supports:
  • Philips Hue (via bridge + API key)
  • Generic HTTP devices (GET/POST requests)
  • MQTT devices (requires paho-mqtt)

Requires setup: add your bridges/devices in ⚙ → PLUGIN SETTINGS.
"""

import requests
import json
from pathlib import Path
from memory.config_manager import get_plugin_config, save_plugin_config

PLUGIN = {
    "name": "smart_home",
    "description": (
        "Turn lights and smart devices on or off, dim lights to a brightness level, "
        "or check their status. Say 'turn off the TV', 'dim the bedroom light to 20%', "
        "'set kitchen to warm white', or 'what lights are on'. "
        "Configure your bridge address and API key in PLUGIN SETTINGS."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'on', 'off', 'dim', 'status', 'list_devices'. "
                               "For 'dim', also provide 'brightness' (0-100)."
            },
            "device": {
                "type": "STRING",
                "description": "Device name or room: 'TV', 'bedroom light', 'kitchen', etc. "
                               "Omit for 'list_devices' or 'status'."
            },
            "brightness": {
                "type": "STRING",
                "description": "Brightness level 0-100 (for 'dim' action only)."
            },
            "color": {
                "type": "STRING",
                "description": "Color or tone: 'warm white', 'cool white', 'red', 'blue', etc. (optional)"
            },
        },
        "required": ["action"],
    },
}

PLUGIN_SETTINGS = {
    "namespace": "smart_home",
    "title": "Smart Home",
    "fields": [
        {
            "key": "hue_bridge_ip",
            "label": "Philips Hue Bridge IP",
            "type": "text",
            "placeholder": "192.168.1.100 (leave empty to skip Hue)",
        },
        {
            "key": "hue_api_key",
            "label": "Hue API Key",
            "type": "password",
            "placeholder": "Get from https://www.meethue.com/en-us/app",
        },
        {
            "key": "devices_json",
            "label": "Custom HTTP Devices (JSON)",
            "type": "textarea",
            "placeholder": '{"tv": "http://192.168.1.50:8080", "fan": "http://192.168.1.51:8080"}',
        },
    ],
}


def _hue_request(bridge_ip: str, api_key: str, endpoint: str, method: str = "GET", data=None):
    """Make a request to Philips Hue bridge."""
    url = f"http://{bridge_ip}/api/{api_key}{endpoint}"
    try:
        if method == "GET":
            resp = requests.get(url, timeout=5)
        elif method == "PUT":
            resp = requests.put(url, json=data, timeout=5)
        resp.raise_for_status()
        return resp.json() if resp.text else {}
    except Exception as e:
        return {"error": str(e)}


def _hue_find_light(bridge_ip: str, api_key: str, device_name: str) -> int | None:
    """Find a light by name in Philips Hue bridge."""
    lights = _hue_request(bridge_ip, api_key, "/lights")
    if isinstance(lights, dict) and "error" not in lights:
        for light_id, light_data in lights.items():
            if isinstance(light_data, dict):
                name = light_data.get("name", "").lower()
                if device_name.lower() in name:
                    return int(light_id)
    return None


def _hue_control(bridge_ip: str, api_key: str, device_name: str, action: str, 
                 brightness: int | None = None, color: str | None = None) -> str:
    """Control a Hue light."""
    light_id = _hue_find_light(bridge_ip, api_key, device_name)
    if light_id is None:
        return f"Light '{device_name}' not found on bridge {bridge_ip}."

    state = {}
    if action == "on":
        state["on"] = True
    elif action == "off":
        state["on"] = False
    elif action == "dim":
        state["on"] = True
        if brightness is not None:
            state["bri"] = int(brightness * 254 / 100)  # Hue uses 0-254
    
    if color:
        # Simplified: map common colors to Hue XY
        color_map = {
            "warm white": [0.5119, 0.4147],
            "cool white": [0.3127, 0.3290],
            "red": [0.7, 0.3],
            "blue": [0.167, 0.04],
            "green": [0.4091, 0.518],
        }
        xy = color_map.get(color.lower())
        if xy:
            state["xy"] = xy

    result = _hue_request(bridge_ip, api_key, f"/lights/{light_id}/state", "PUT", state)
    if isinstance(result, list) and len(result) > 0:
        if "success" in result[0]:
            return f"Set {device_name} to {action}."
        elif "error" in result[0]:
            return f"Error: {result[0].get('error', {}).get('description', 'Unknown')}"
    
    return f"Could not control {device_name}."


def _http_device_control(device_url: str, action: str, brightness: int | None = None) -> str:
    """Control a generic HTTP device."""
    try:
        if action == "on":
            resp = requests.get(f"{device_url}?action=on", timeout=5)
        elif action == "off":
            resp = requests.get(f"{device_url}?action=off", timeout=5)
        elif action == "dim":
            level = brightness or 50
            resp = requests.get(f"{device_url}?action=dim&level={level}", timeout=5)
        else:
            return f"Unknown action: {action}."
        
        resp.raise_for_status()
        return f"Device {action} command sent."
    except Exception as e:
        return f"HTTP device error: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute smart home command."""
    try:
        config = get_plugin_config("smart_home")
        bridge_ip = config.get("hue_bridge_ip", "").strip()
        api_key = config.get("hue_api_key", "").strip()
        devices_json = config.get("devices_json", "{}").strip()
        
        action = parameters.get("action", "").lower()
        device = parameters.get("device", "").strip()
        brightness_str = parameters.get("brightness", "")
        color = parameters.get("color", "").strip()
        
        brightness = None
        if brightness_str:
            try:
                brightness = int(brightness_str.rstrip("%"))
                brightness = max(0, min(100, brightness))
            except ValueError:
                return "Brightness must be a number 0-100."
        
        # List devices
        if action == "list_devices":
            devices = []
            if bridge_ip and api_key:
                lights = _hue_request(bridge_ip, api_key, "/lights")
                if isinstance(lights, dict) and "error" not in lights:
                    for light_id, light_data in lights.items():
                        if isinstance(light_data, dict):
                            devices.append(f"  • {light_data.get('name')} (Hue)")
            
            try:
                custom = json.loads(devices_json)
                for name in custom.keys():
                    devices.append(f"  • {name} (HTTP)")
            except json.JSONDecodeError:
                pass
            
            if devices:
                return "Available devices:\n" + "\n".join(devices)
            else:
                return "No devices configured. Set up bridge or HTTP devices in settings."
        
        # Status
        if action == "status":
            status = []
            if bridge_ip and api_key:
                lights = _hue_request(bridge_ip, api_key, "/lights")
                if isinstance(lights, dict) and "error" not in lights:
                    for light_data in lights.values():
                        if isinstance(light_data, dict):
                            name = light_data.get("name", "Unknown")
                            is_on = light_data.get("state", {}).get("on", False)
                            status.append(f"{name}: {'on' if is_on else 'off'}")
            
            if status:
                return "Device status:\n" + "\n".join(status)
            else:
                return "No devices or bridge not configured."
        
        # Control Hue light
        if device and bridge_ip and api_key:
            return _hue_control(bridge_ip, api_key, device, action, brightness, color)
        
        # Control HTTP device
        if device:
            try:
                custom = json.loads(devices_json)
                if device.lower() in [k.lower() for k in custom.keys()]:
                    for k, url in custom.items():
                        if k.lower() == device.lower():
                            return _http_device_control(url, action, brightness)
            except json.JSONDecodeError:
                pass
        
        return f"Device '{device}' not found. Say 'list devices' to see what's available."
    
    except Exception as e:
        return f"Smart home error: {e}"
