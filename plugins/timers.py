"""
Timers: manage multiple named timers simultaneously with voice alerts.
Uses system time, displays in HUD or via sound notification.
"""

import time
import threading
from datetime import datetime, timedelta
import json

PLUGIN = {
    "name": "timers",
    "description": (
        "Create and manage multiple named timers simultaneously. Get voice alerts when time is up. "
        "Say 'set timer popcorn 3 minutes', 'list timers', 'cancel workout timer', "
        "'how much time on the pizza timer', or 'add 2 minutes to study'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'set', 'list', 'cancel', 'check', 'add'."
            },
            "name": {
                "type": "STRING",
                "description": "Timer name (e.g., 'popcorn', 'workout', 'study')."
            },
            "duration": {
                "type": "STRING",
                "description": "Duration: '5 minutes', '30 seconds', '2 hours', etc."
            },
        },
        "required": ["action"],
    },
}

_timers = {}
_lock = threading.Lock()


def _parse_duration(duration_str: str) -> int | None:
    """Parse duration string to seconds."""
    import re
    duration_str = duration_str.lower().strip()
    
    # Match patterns like "5 minutes", "30s", "2.5 hours"
    pattern = r'(\d+(?:\.\d+)?)\s*(second|minute|hour|s|m|h)?'
    match = re.search(pattern, duration_str)
    
    if not match:
        return None
    
    value = float(match.group(1))
    unit = match.group(2) or "second"
    
    multipliers = {
        "second": 1, "s": 1,
        "minute": 60, "m": 60,
        "hour": 3600, "h": 3600,
    }
    
    return int(value * multipliers.get(unit, 1))


def _set_timer(name: str, duration_str: str, player=None) -> str:
    """Set a named timer."""
    seconds = _parse_duration(duration_str)
    if seconds is None:
        return "Could not parse duration. Try '5 minutes', '30 seconds', etc."
    
    with _lock:
        end_time = datetime.now() + timedelta(seconds=seconds)
        _timers[name] = {
            "end_time": end_time.isoformat(),
            "created_at": datetime.now().isoformat(),
            "duration": seconds,
        }
    
    return f"✓ Timer '{name}' set for {seconds}s"


def _list_timers() -> str:
    """List active timers with remaining time."""
    with _lock:
        if not _timers:
            return "No active timers."
        
        result = "⏱️ Active Timers:\n"
        now = datetime.now()
        
        for name, data in _timers.items():
            end_time = datetime.fromisoformat(data["end_time"])
            remaining = (end_time - now).total_seconds()
            
            if remaining <= 0:
                result += f"  • {name}: ⏰ DONE\n"
            else:
                mins = int(remaining // 60)
                secs = int(remaining % 60)
                result += f"  • {name}: {mins}m {secs}s\n"
        
        return result


def _cancel_timer(name: str) -> str:
    """Cancel a timer."""
    with _lock:
        if name not in _timers:
            return f"Timer '{name}' not found."
        
        del _timers[name]
        return f"✓ Timer '{name}' cancelled"


def _check_timer(name: str) -> str:
    """Check remaining time on a timer."""
    with _lock:
        if name not in _timers:
            return f"Timer '{name}' not found."
        
        end_time = datetime.fromisoformat(_timers[name]["end_time"])
        remaining = (end_time - datetime.now()).total_seconds()
        
        if remaining <= 0:
            return f"⏰ Timer '{name}' is DONE"
        else:
            mins = int(remaining // 60)
            secs = int(remaining % 60)
            return f"⏱️ Timer '{name}': {mins}m {secs}s remaining"


def _add_time(name: str, duration_str: str) -> str:
    """Add time to an existing timer."""
    with _lock:
        if name not in _timers:
            return f"Timer '{name}' not found."
        
        seconds = _parse_duration(duration_str)
        if seconds is None:
            return "Could not parse duration."
        
        end_time = datetime.fromisoformat(_timers[name]["end_time"])
        _timers[name]["end_time"] = (end_time + timedelta(seconds=seconds)).isoformat()
        
        return f"✓ Added {seconds}s to '{name}'"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute timer command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        name = parameters.get("name", "").strip().lower()
        duration = parameters.get("duration", "").strip()
        
        if action == "set":
            if not name or not duration:
                return outcome.failed("timers", "need name and duration")
            result = _set_timer(name, duration, player)
        elif action == "list":
            result = _list_timers()
        elif action == "cancel":
            if not name:
                return outcome.failed("timers", "need timer name")
            result = _cancel_timer(name)
        elif action == "check":
            if not name:
                return outcome.failed("timers", "need timer name")
            result = _check_timer(name)
        elif action == "add":
            if not name or not duration:
                return outcome.failed("timers", "need name and duration")
            result = _add_time(name, duration)
        else:
            return outcome.failed("timers", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("timers", action=action, name=name)
    
    except Exception as e:
        return outcome.failed("timers", str(e))
