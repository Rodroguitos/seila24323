"""
Habit tracker: build habits, track streaks, reminders, habit insights.
"""

import json
from pathlib import Path
from datetime import datetime, timedelta

PLUGIN = {
    "name": "habits",
    "description": (
        "Habit tracker: create habits, track daily streaks, set reminders, view insights. "
        "Say 'create habit drink water', 'log habit exercise', 'my habits', 'habit streak', or 'habit insights'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "create, log, view, streak, insights, reminder, delete.",
            },
            "habit_name": {
                "type": "STRING",
                "description": "Name of the habit (e.g. 'drink water', 'exercise', 'meditation').",
            },
            "frequency": {
                "type": "STRING",
                "description": "daily, weekly, or specific days (e.g. 'Mon,Wed,Fri').",
            },
            "reminder_time": {
                "type": "STRING",
                "description": "Time for reminder in HH:MM format (e.g. '08:00').",
            },
        },
        "required": ["action"],
    },
}

HABITS_FILE = Path.home() / ".jarvis" / "habits_data.json"


def _load_habits() -> dict:
    """Load habits data."""
    try:
        if HABITS_FILE.exists():
            with open(HABITS_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    
    return {
        "habits": [],
        "logs": [],
    }


def _save_habits(data: dict) -> None:
    """Save habits data."""
    try:
        HABITS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(HABITS_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def _create_habit(habit_name: str, frequency: str = "daily", reminder_time: str = None) -> str:
    """Create a new habit."""
    try:
        habits_data = _load_habits()
        
        # Check if habit already exists
        if any(h["name"].lower() == habit_name.lower() for h in habits_data["habits"]):
            return f"Habit '{habit_name}' already exists"
        
        habit = {
            "id": len(habits_data["habits"]) + 1,
            "name": habit_name,
            "frequency": frequency,
            "reminder_time": reminder_time,
            "created_at": datetime.now().isoformat(),
            "current_streak": 0,
            "best_streak": 0,
            "last_logged": None,
        }
        
        habits_data["habits"].append(habit)
        _save_habits(habits_data)
        
        return f"✓ Habit created: {habit_name} ({frequency})"
    
    except Exception as e:
        return f"Create habit error: {str(e)}"


def _log_habit(habit_name: str) -> str:
    """Log completion of a habit today."""
    try:
        habits_data = _load_habits()
        
        # Find habit
        habit = None
        for h in habits_data["habits"]:
            if h["name"].lower() == habit_name.lower():
                habit = h
                break
        
        if not habit:
            return f"Habit '{habit_name}' not found"
        
        today = datetime.now().date().isoformat()
        
        # Check if already logged today
        if habit.get("last_logged") == today:
            return f"✓ {habit_name} already logged today"
        
        # Log the habit
        log_entry = {
            "habit_id": habit["id"],
            "habit_name": habit_name,
            "date": today,
            "timestamp": datetime.now().isoformat(),
        }
        
        habits_data["logs"].append(log_entry)
        
        # Update streak
        yesterday = (datetime.now() - timedelta(days=1)).date().isoformat()
        was_logged_yesterday = any(
            log["habit_id"] == habit["id"] and log["date"] == yesterday
            for log in habits_data["logs"]
        )
        
        if was_logged_yesterday or habit.get("last_logged") is None:
            habit["current_streak"] = habit.get("current_streak", 0) + 1
        else:
            habit["current_streak"] = 1
        
        # Update best streak
        if habit["current_streak"] > habit.get("best_streak", 0):
            habit["best_streak"] = habit["current_streak"]
        
        habit["last_logged"] = today
        
        _save_habits(habits_data)
        
        return f"✓ Logged: {habit_name} (Streak: {habit['current_streak']} days 🔥)"
    
    except Exception as e:
        return f"Log habit error: {str(e)}"


def _view_habits() -> str:
    """View all habits and their status."""
    try:
        habits_data = _load_habits()
        
        if not habits_data["habits"]:
            return "No habits created yet. Try 'create habit drink water'."
        
        result = "📋 Your Habits:\n"
        today = datetime.now().date().isoformat()
        
        for habit in habits_data["habits"]:
            status = "✓" if habit.get("last_logged") == today else "○"
            streak = habit.get("current_streak", 0)
            result += f"  {status} {habit['name']} - Streak: {streak}d 🔥\n"
        
        return result
    
    except Exception as e:
        return f"View habits error: {str(e)}"


def _get_habit_streak(habit_name: str) -> str:
    """Get streak information for a specific habit."""
    try:
        habits_data = _load_habits()
        
        habit = None
        for h in habits_data["habits"]:
            if h["name"].lower() == habit_name.lower():
                habit = h
                break
        
        if not habit:
            return f"Habit '{habit_name}' not found"
        
        current = habit.get("current_streak", 0)
        best = habit.get("best_streak", 0)
        
        result = f"🔥 {habit_name}:\n"
        result += f"  Current Streak: {current} days\n"
        result += f"  Best Streak: {best} days\n"
        result += f"  Last Logged: {habit.get('last_logged', 'Never')}"
        
        return result
    
    except Exception as e:
        return f"Streak error: {str(e)}"


def _get_habits_insights() -> str:
    """Get insights about habit progress."""
    try:
        habits_data = _load_habits()
        
        if not habits_data["habits"]:
            return "No habits to analyze yet."
        
        result = "📊 Habit Insights:\n\n"
        
        # Total habits
        result += f"Total Habits: {len(habits_data['habits'])}\n"
        
        # Active streaks (today)
        today = datetime.now().date().isoformat()
        completed_today = sum(1 for h in habits_data["habits"] if h.get("last_logged") == today)
        result += f"Completed Today: {completed_today}/{len(habits_data['habits'])}\n\n"
        
        # Best streaks
        sorted_habits = sorted(habits_data["habits"], key=lambda x: x.get("best_streak", 0), reverse=True)
        
        result += "🏆 Best Streaks:\n"
        for habit in sorted_habits[:5]:
            if habit.get("best_streak", 0) > 0:
                result += f"  • {habit['name']}: {habit['best_streak']} days\n"
        
        # Consistency score (percentage of habits logged in last 7 days)
        last_7_days = [
            (datetime.now() - timedelta(days=i)).date().isoformat()
            for i in range(7)
        ]
        
        total_possible = len(habits_data["habits"]) * 7
        completed_in_week = sum(
            1 for log in habits_data["logs"]
            if log["date"] in last_7_days
        )
        
        consistency = int((completed_in_week / total_possible * 100)) if total_possible > 0 else 0
        result += f"\n📈 Consistency (Last 7 days): {consistency}%"
        
        return result
    
    except Exception as e:
        return f"Insights error: {str(e)}"


def _delete_habit(habit_name: str) -> str:
    """Delete a habit."""
    try:
        habits_data = _load_habits()
        
        original_count = len(habits_data["habits"])
        habits_data["habits"] = [
            h for h in habits_data["habits"]
            if h["name"].lower() != habit_name.lower()
        ]
        
        if len(habits_data["habits"]) < original_count:
            _save_habits(habits_data)
            return f"✓ Deleted habit: {habit_name}"
        else:
            return f"Habit '{habit_name}' not found"
    
    except Exception as e:
        return f"Delete error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute habits command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        habit_name = parameters.get("habit_name", "").strip()
        frequency = parameters.get("frequency", "daily").strip()
        reminder_time = parameters.get("reminder_time", "").strip()
        
        if not action:
            return outcome.failed("habits", "need action")
        
        if action == "create":
            if not habit_name:
                return outcome.failed("habits", "need habit name")
            result = _create_habit(habit_name, frequency, reminder_time)
        elif action == "log":
            if not habit_name:
                return outcome.failed("habits", "need habit name")
            result = _log_habit(habit_name)
        elif action == "view":
            result = _view_habits()
        elif action == "streak":
            if not habit_name:
                return outcome.failed("habits", "need habit name")
            result = _get_habit_streak(habit_name)
        elif action == "insights":
            result = _get_habits_insights()
        elif action == "delete":
            if not habit_name:
                return outcome.failed("habits", "need habit name")
            result = _delete_habit(habit_name)
        else:
            return outcome.failed("habits", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(result)
            except Exception:
                pass
        
        return outcome.done("habits", action=action)
    
    except Exception as e:
        return outcome.failed("habits", str(e))
