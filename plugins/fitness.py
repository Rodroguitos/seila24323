"""
Fitness tracker: workout logging, calorie counter, step counter, sleep tracking.
"""

import json
from pathlib import Path
from datetime import datetime, timedelta

PLUGIN = {
    "name": "fitness",
    "description": (
        "Fitness tracker: log workouts, track calories, steps, sleep, weight. "
        "Say 'log workout 1 hour running', 'calorie counter', 'steps today', 'sleep 8 hours' or 'weight 75kg'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "log_workout, log_calories, log_steps, log_sleep, log_weight, today_summary, week_summary.",
            },
            "value": {
                "type": "STRING",
                "description": "Duration (e.g. '1 hour'), calories (e.g. '500'), steps, sleep hours, or weight.",
            },
            "exercise_type": {
                "type": "STRING",
                "description": "running, cycling, swimming, gym, yoga, walking, etc.",
            },
        },
        "required": ["action"],
    },
}

FITNESS_DATA_FILE = Path.home() / ".jarvis" / "fitness_data.json"


def _load_fitness_data() -> dict:
    """Load fitness tracking data."""
    try:
        if FITNESS_DATA_FILE.exists():
            with open(FITNESS_DATA_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    
    return {
        "workouts": [],
        "calories": [],
        "steps": [],
        "sleep": [],
        "weight": [],
    }


def _save_fitness_data(data: dict) -> None:
    """Save fitness tracking data."""
    try:
        FITNESS_DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(FITNESS_DATA_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def _log_workout(exercise_type: str, duration_str: str) -> str:
    """Log a workout session."""
    try:
        # Parse duration: "1 hour", "30 minutes", "45m", etc
        duration_minutes = 0
        
        if "hour" in duration_str.lower():
            parts = duration_str.lower().split()
            hours = float(parts[0])
            duration_minutes = int(hours * 60)
        elif "minute" in duration_str.lower() or "min" in duration_str.lower():
            parts = duration_str.lower().split()
            duration_minutes = int(float(parts[0]))
        else:
            try:
                duration_minutes = int(float(duration_str))
            except ValueError:
                return "Invalid duration format"
        
        fitness_data = _load_fitness_data()
        
        # Estimate calories burned (rough approximation)
        calories_map = {
            "running": 10,      # ~10 cal/min
            "cycling": 8,
            "swimming": 11,
            "gym": 7,
            "yoga": 3,
            "walking": 4,
            "football": 9,
        }
        
        cal_per_min = calories_map.get(exercise_type.lower(), 5)
        calories_burned = int(duration_minutes * cal_per_min)
        
        workout = {
            "type": exercise_type,
            "duration_minutes": duration_minutes,
            "calories_burned": calories_burned,
            "timestamp": datetime.now().isoformat(),
        }
        
        fitness_data["workouts"].append(workout)
        _save_fitness_data(fitness_data)
        
        return f"💪 Logged: {duration_minutes}min {exercise_type} (~{calories_burned} cal burned)"
    
    except Exception as e:
        return f"Workout logging error: {str(e)}"


def _log_calories(calories: str) -> str:
    """Log calorie intake."""
    try:
        cal_amount = int(float(calories))
        
        fitness_data = _load_fitness_data()
        fitness_data["calories"].append({
            "amount": cal_amount,
            "timestamp": datetime.now().isoformat(),
        })
        _save_fitness_data(fitness_data)
        
        return f"🍽️ Logged: {cal_amount} calories"
    
    except ValueError:
        return "Invalid calorie value"
    except Exception as e:
        return f"Calorie logging error: {str(e)}"


def _log_steps(steps: str) -> str:
    """Log daily steps."""
    try:
        step_count = int(float(steps))
        
        fitness_data = _load_fitness_data()
        fitness_data["steps"].append({
            "count": step_count,
            "timestamp": datetime.now().isoformat(),
        })
        _save_fitness_data(fitness_data)
        
        return f"👟 Logged: {step_count:,} steps"
    
    except ValueError:
        return "Invalid step count"
    except Exception as e:
        return f"Steps logging error: {str(e)}"


def _log_sleep(hours: str) -> str:
    """Log sleep duration."""
    try:
        sleep_hours = float(hours)
        
        fitness_data = _load_fitness_data()
        fitness_data["sleep"].append({
            "hours": sleep_hours,
            "timestamp": datetime.now().isoformat(),
        })
        _save_fitness_data(fitness_data)
        
        return f"😴 Logged: {sleep_hours}h sleep"
    
    except ValueError:
        return "Invalid sleep duration"
    except Exception as e:
        return f"Sleep logging error: {str(e)}"


def _log_weight(weight: str) -> str:
    """Log body weight."""
    try:
        weight_val = float(weight)
        
        fitness_data = _load_fitness_data()
        fitness_data["weight"].append({
            "kg": weight_val,
            "timestamp": datetime.now().isoformat(),
        })
        _save_fitness_data(fitness_data)
        
        return f"⚖️ Logged: {weight_val}kg"
    
    except ValueError:
        return "Invalid weight value"
    except Exception as e:
        return f"Weight logging error: {str(e)}"


def _get_today_summary() -> str:
    """Get today's fitness summary."""
    try:
        fitness_data = _load_fitness_data()
        today = datetime.now().date().isoformat()
        
        result = f"📊 Today's Summary ({today}):\n"
        
        # Workouts today
        workouts_today = [w for w in fitness_data["workouts"] if w["timestamp"].startswith(today)]
        if workouts_today:
            total_duration = sum(w["duration_minutes"] for w in workouts_today)
            total_cal = sum(w["calories_burned"] for w in workouts_today)
            result += f"  💪 Workouts: {len(workouts_today)} ({total_duration}min, {total_cal} cal burned)\n"
        else:
            result += "  💪 No workouts yet\n"
        
        # Steps today
        steps_today = [s for s in fitness_data["steps"] if s["timestamp"].startswith(today)]
        if steps_today:
            total_steps = sum(s["count"] for s in steps_today)
            result += f"  👟 Steps: {total_steps:,}\n"
        else:
            result += "  👟 Steps: Not logged\n"
        
        # Calories today
        cal_today = [c for c in fitness_data["calories"] if c["timestamp"].startswith(today)]
        if cal_today:
            total_cal_intake = sum(c["amount"] for c in cal_today)
            result += f"  🍽️ Calories: {total_cal_intake}\n"
        else:
            result += "  🍽️ Calories: Not logged\n"
        
        # Sleep last night
        sleep_today = [s for s in fitness_data["sleep"] if s["timestamp"].startswith(today)]
        if sleep_today:
            total_sleep = sum(s["hours"] for s in sleep_today)
            result += f"  😴 Sleep: {total_sleep}h"
        
        return result
    
    except Exception as e:
        return f"Summary error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute fitness command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        value = parameters.get("value", "").strip()
        exercise_type = parameters.get("exercise_type", "").strip()
        
        if not action:
            return outcome.failed("fitness", "need action")
        
        if action == "log_workout":
            if not value or not exercise_type:
                return outcome.failed("fitness", "need duration and exercise type")
            result = _log_workout(exercise_type, value)
        elif action == "log_calories":
            if not value:
                return outcome.failed("fitness", "need calorie amount")
            result = _log_calories(value)
        elif action == "log_steps":
            if not value:
                return outcome.failed("fitness", "need step count")
            result = _log_steps(value)
        elif action == "log_sleep":
            if not value:
                return outcome.failed("fitness", "need sleep hours")
            result = _log_sleep(value)
        elif action == "log_weight":
            if not value:
                return outcome.failed("fitness", "need weight")
            result = _log_weight(value)
        elif action == "today_summary":
            result = _get_today_summary()
        elif action == "week_summary":
            result = "Weekly summary feature coming soon"
        else:
            return outcome.failed("fitness", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(result)
            except Exception:
                pass
        
        return outcome.done("fitness", action=action)
    
    except Exception as e:
        return outcome.failed("fitness", str(e))
