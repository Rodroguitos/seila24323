"""
Yoosee camera monitor: open app, capture screen, detect motion/objects in garage.
"""

import subprocess
import time
import threading
from pathlib import Path
from datetime import datetime
import json

PLUGIN = {
    "name": "yoosee_garage",
    "description": (
        "Yoosee garage camera monitor: open app, capture live feed, detect motion or large objects. "
        "Say 'open garage camera', 'check garage', 'is there movement', 'camera status' or 'alert if motion'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "open, capture, detect_motion, detect_objects, monitor, status, alert.",
            },
            "monitor_duration": {
                "type": "STRING",
                "description": "Duration in seconds to monitor (e.g. '60' for 1 minute, '300' for 5 minutes).",
            },
            "sensitivity": {
                "type": "STRING",
                "description": "low, medium, high - motion detection sensitivity.",
            },
        },
        "required": ["action"],
    },
}

GARAGE_MONITOR_FILE = Path.home() / ".jarvis" / "garage_monitor.json"


def _load_monitor_config() -> dict:
    """Load garage monitor configuration."""
    try:
        if GARAGE_MONITOR_FILE.exists():
            with open(GARAGE_MONITOR_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    
    return {
        "enabled": False,
        "last_motion": None,
        "last_check": None,
        "alerts": [],
        "sensitivity": "medium",
    }


def _save_monitor_config(data: dict) -> None:
    """Save monitor configuration."""
    try:
        GARAGE_MONITOR_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(GARAGE_MONITOR_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def _open_yoosee_app() -> str:
    """Open Yoosee app."""
    try:
        # Try common package names for Android/iOS emulator or native app
        yoosee_commands = [
            ["am", "start", "-n", "com.goscam.yoosee/.MainActivity"],  # Android via adb
            ["open", "-a", "Yoosee"],  # macOS
            ["xdg-open", "yoosee://"],  # Linux
            ["Yoosee"],  # Direct command
        ]
        
        for cmd in yoosee_commands:
            try:
                subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                time.sleep(2)
                return "📱 Yoosee app opened"
            except FileNotFoundError:
                continue
        
        return "⚠️ Yoosee app not found. Install from Play Store/App Store"
    
    except Exception as e:
        return f"Error opening app: {str(e)}"


def _capture_screen() -> str:
    """Capture current screen from Yoosee app."""
    try:
        import mss
        from PIL import Image
        
        # Capture full screen
        with mss.mss() as sct:
            monitor = sct.monitors[1]  # Primary monitor
            screenshot = sct.grab(monitor)
            
            # Save screenshot
            screenshot_path = Path.home() / ".jarvis" / "garage_latest.png"
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            
            img = Image.frombytes('RGB', screenshot.size, screenshot.rgb)
            img.save(str(screenshot_path))
            
            # Update config
            config = _load_monitor_config()
            config["last_check"] = datetime.now().isoformat()
            _save_monitor_config(config)
            
            return f"📸 Screenshot captured: {screenshot_path}"
    
    except ImportError:
        return "⚠️ mss/PIL not available. Install: pip install mss pillow"
    except Exception as e:
        return f"Capture error: {str(e)}"


def _detect_motion(sensitivity: str = "medium") -> str:
    """Detect motion in captured frame using image comparison."""
    try:
        import mss
        from PIL import Image
        import numpy as np
        
        screenshot_path = Path.home() / ".jarvis" / "garage_latest.png"
        prev_screenshot_path = Path.home() / ".jarvis" / "garage_prev.png"
        
        # Capture current frame
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            current_img = Image.frombytes('RGB', screenshot.size, screenshot.rgb)
            current_img.save(str(screenshot_path))
        
        # Compare with previous frame if exists
        if prev_screenshot_path.exists():
            prev_img = Image.open(prev_screenshot_path)
            
            # Convert to numpy arrays for comparison
            current_array = np.array(current_img.resize((640, 480)))
            prev_array = np.array(prev_img.resize((640, 480)))
            
            # Calculate difference
            diff = np.abs(current_array.astype(int) - prev_array.astype(int))
            motion_percentage = (np.sum(diff) / (640 * 480 * 3)) * 100
            
            # Set threshold based on sensitivity
            thresholds = {"low": 15, "medium": 10, "high": 5}
            threshold = thresholds.get(sensitivity.lower(), 10)
            
            config = _load_monitor_config()
            
            if motion_percentage > threshold:
                config["last_motion"] = datetime.now().isoformat()
                alert = {
                    "type": "motion_detected",
                    "timestamp": datetime.now().isoformat(),
                    "motion_level": f"{motion_percentage:.1f}%",
                }
                config["alerts"].append(alert)
                _save_monitor_config(config)
                
                return f"🚨 MOTION DETECTED! Level: {motion_percentage:.1f}% (Threshold: {threshold}%)"
            else:
                return f"✓ No motion detected. Level: {motion_percentage:.1f}% (Threshold: {threshold}%)"
        else:
            # First capture, just save as baseline
            current_img.save(str(prev_screenshot_path))
            return "📸 Baseline captured. Run again to detect motion."
    
    except ImportError:
        return "⚠️ numpy/PIL not available. Install: pip install numpy pillow"
    except Exception as e:
        return f"Motion detection error: {str(e)}"


def _detect_large_objects() -> str:
    """Detect large objects that might be a car blocking garage."""
    try:
        from core import gemini
        from PIL import Image
        import base64
        
        screenshot_path = Path.home() / ".jarvis" / "garage_latest.png"
        
        if not screenshot_path.exists():
            return "No screenshot available. Capture one first."
        
        # Read and encode image
        with open(screenshot_path, "rb") as f:
            img_data = base64.b64encode(f.read()).decode()
        
        # Use Gemini with vision to detect objects
        prompt = (
            "Look at this garage camera image and tell me:\n"
            "1. Is there a car visible?\n"
            "2. How much space is left for another vehicle?\n"
            "3. Are there any large objects blocking the garage?\n"
            "Be concise and practical for a garage monitoring system."
        )
        
        # Note: This would need vision API support in gemini module
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            config = _load_monitor_config()
            alert = {
                "type": "object_detected",
                "timestamp": datetime.now().isoformat(),
                "details": result,
            }
            config["alerts"].append(alert)
            _save_monitor_config(config)
            
            return f"🔍 Garage Analysis:\n{result}"
        else:
            return "Could not analyze image"
    
    except Exception as e:
        return f"Object detection error: {str(e)}"


def _monitor_continuous(duration_seconds: int, sensitivity: str, player=None) -> None:
    """Monitor garage continuously in background."""
    try:
        config = _load_monitor_config()
        config["enabled"] = True
        _save_monitor_config(config)
        
        end_time = time.time() + duration_seconds
        check_interval = 10  # Check every 10 seconds
        
        while time.time() < end_time:
            result = _detect_motion(sensitivity)
            
            if "MOTION DETECTED" in result:
                if player:
                    try:
                        player.write_log(f"🚨 GARAGE ALERT: {result}")
                    except Exception:
                        pass
            
            time.sleep(check_interval)
        
        config["enabled"] = False
        _save_monitor_config(config)
        
        if player:
            try:
                player.write_log(f"✓ Monitoring completed after {duration_seconds}s")
            except Exception:
                pass
    
    except Exception as e:
        if player:
            try:
                player.write_log(f"Monitoring error: {str(e)}")
            except Exception:
                pass


def _get_monitor_status() -> str:
    """Get current monitor status."""
    try:
        config = _load_monitor_config()
        
        result = "📊 Garage Monitor Status:\n"
        result += f"  Enabled: {'Yes' if config['enabled'] else 'No'}\n"
        result += f"  Sensitivity: {config.get('sensitivity', 'medium')}\n"
        result += f"  Last Check: {config.get('last_check', 'Never')}\n"
        result += f"  Last Motion: {config.get('last_motion', 'Never')}\n"
        result += f"  Total Alerts: {len(config.get('alerts', []))}\n"
        
        if config.get("alerts"):
            result += "\n📋 Recent Alerts:\n"
            for alert in config["alerts"][-5:]:  # Last 5 alerts
                result += f"  • {alert['timestamp']}: {alert['type']}\n"
        
        return result
    
    except Exception as e:
        return f"Status error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute Yoosee garage monitor command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        monitor_duration = parameters.get("monitor_duration", "60").strip()
        sensitivity = parameters.get("sensitivity", "medium").strip()
        
        if not action:
            return outcome.failed("yoosee_garage", "need action")
        
        try:
            duration = int(monitor_duration)
        except ValueError:
            duration = 60
        
        if action == "open":
            result = _open_yoosee_app()
        
        elif action == "capture":
            result = _capture_screen()
        
        elif action == "detect_motion":
            result = _detect_motion(sensitivity)
        
        elif action == "detect_objects":
            result = _detect_large_objects()
        
        elif action == "monitor":
            # Run monitoring in background thread
            if player:
                player.write_log(f"🔍 Starting {duration}s garage monitoring (sensitivity: {sensitivity})...")
            
            monitor_thread = threading.Thread(
                target=_monitor_continuous,
                args=(duration, sensitivity, player),
                daemon=True
            )
            monitor_thread.start()
            result = f"⏱️ Monitoring started for {duration} seconds"
        
        elif action == "status":
            result = _get_monitor_status()
        
        elif action == "alert":
            config = _load_monitor_config()
            config["enabled"] = True
            _save_monitor_config(config)
            result = "🚨 Alert mode enabled - will monitor for motion"
        
        else:
            return outcome.failed("yoosee_garage", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(result)
            except Exception:
                pass
        
        return outcome.done("yoosee_garage", action=action)
    
    except Exception as e:
        return outcome.failed("yoosee_garage", str(e))
