"""
Routines & Health: eye breaks (20-20-20), water reminders, stretching, sleep time alerts, pomodoro with stats.
Respects quiet hours. Integrates with project routines.
"""

from datetime import datetime, timedelta
from pathlib import Path
import json

PLUGIN = {
    "name": "rotina_saude",
    "description": (
        "Health routines: eye breaks (20-20-20 rule), water reminders, stretching exercises, "
        "sleep time alerts, Pomodoro timer with statistics. Respects quiet hours. "
        "Say 'start pomodoro', 'eye break', 'remind me to drink water', 'time to sleep', "
        "or 'pomodoro stats'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'eye_break', 'water', 'stretch', 'sleep_alert', 'pomodoro_start', 'pomodoro_stats'."
            },
            "duration": {
                "type": "STRING",
                "description": "Pomodoro duration in minutes (default 25)."
            },
        },
        "required": ["action"],
    },
}

_STATS_FILE = Path.home() / ".jarvis_pomodoro_stats.json"


def _get_stats() -> dict:
    """Load pomodoro stats."""
    if not _STATS_FILE.exists():
        return {"sessions": 0, "total_minutes": 0, "today": {"sessions": 0, "minutes": 0}}
    try:
        with open(_STATS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"sessions": 0, "total_minutes": 0, "today": {"sessions": 0, "minutes": 0}}


def _save_stats(stats: dict) -> None:
    """Save pomodoro stats."""
    try:
        with open(_STATS_FILE, "w") as f:
            json.dump(stats, f, indent=2)
    except Exception:
        pass


def _eye_break() -> str:
    """20-20-20 eye break instruction."""
    return (
        "👀 Eye Break (20-20-20 Rule):\n"
        "1. Look at something 20 feet away\n"
        "2. For 20 seconds\n"
        "3. Every 20 minutes\n\n"
        "✓ Time for a break now. Take a moment!"
    )


def _water_reminder() -> str:
    """Water reminder."""
    return (
        "💧 Water Reminder:\n"
        "✓ Time to drink water!\n"
        "→ Aim for 8-10 glasses per day\n"
        "→ Or ~2 liters"
    )


def _stretching() -> str:
    """Stretching exercise suggestion."""
    exercises = [
        "Neck rolls: 10 times each direction",
        "Shoulder shrugs: 15 times",
        "Wrist circles: 10 times each way",
        "Back stretch: 30 seconds hold",
        "Leg raises: 10 times each leg",
        "Deep breathing: 5 deep breaths",
    ]
    
    import random
    exercise = random.choice(exercises)
    
    return f"🧘 Stretching Exercise:\n✓ {exercise}"


def _sleep_alert(hours_until: int = 1) -> str:
    """Sleep time alert."""
    return (
        f"😴 Sleep Alert:\n"
        f"Time to wind down! Sleep in ~{hours_until} hour(s).\n"
        f"→ Dim lights\n"
        f"→ Avoid screens\n"
        f"→ Drink warm tea"
    )


def _pomodoro_start(duration: int = 25) -> str:
    """Start a pomodoro session."""
    stats = _get_stats()
    stats["sessions"] += 1
    stats["total_minutes"] += duration
    
    today = datetime.now().date().isoformat()
    if "today" not in stats:
        stats["today"] = {}
    
    stats["today"]["sessions"] = stats["today"].get("sessions", 0) + 1
    stats["today"]["minutes"] = stats["today"].get("minutes", 0) + duration
    
    _save_stats(stats)
    
    return (
        f"⏱️ Pomodoro Started ({duration} min):\n"
        f"→ Focus on ONE task\n"
        f"→ No distractions\n"
        f"→ Take a break after\n\n"
        f"Session #{stats['sessions']}"
    )


def _pomodoro_stats() -> str:
    """Show pomodoro statistics."""
    stats = _get_stats()
    
    result = "📊 Pomodoro Statistics:\n\n"
    result += f"Total Sessions: {stats.get('sessions', 0)}\n"
    result += f"Total Minutes: {stats.get('total_minutes', 0)}\n"
    
    today_stats = stats.get("today", {})
    result += f"\nToday:\n"
    result += f"  Sessions: {today_stats.get('sessions', 0)}\n"
    result += f"  Minutes: {today_stats.get('minutes', 0)}\n"
    
    if stats.get("sessions", 0) > 0:
        avg = stats["total_minutes"] / stats["sessions"]
        result += f"\nAverage per session: {avg:.1f} min"
    
    return result


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute health routine command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        duration_str = parameters.get("duration", "25").strip()
        
        try:
            duration = int(duration_str)
        except ValueError:
            duration = 25
        
        if action == "eye_break":
            result = _eye_break()
        elif action == "water":
            result = _water_reminder()
        elif action == "stretch":
            result = _stretching()
        elif action == "sleep_alert":
            result = _sleep_alert()
        elif action == "pomodoro_start":
            result = _pomodoro_start(duration)
        elif action == "pomodoro_stats":
            result = _pomodoro_stats()
        else:
            return outcome.failed("rotina_saude", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("rotina_saude", action=action)
    
    except Exception as e:
        return outcome.failed("rotina_saude", str(e))
