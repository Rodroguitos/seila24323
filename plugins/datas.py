"""
Datas: birthdays, holidays, days until a date, countdown with time left, work days calculation.
Local calendar data, no network.
"""

from datetime import datetime, timedelta
from pathlib import Path
import json

PLUGIN = {
    "name": "datas",
    "description": (
        "Date tools: track birthdays and holidays, calculate days until an event, "
        "countdown with time remaining, count work days between dates. Say 'add birthday for Maria on 2025-05-15', "
        "'days until Christmas', 'countdown New Year', or 'work days until deadline'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'add_birthday', 'list_dates', 'countdown', 'work_days', 'days_until'."
            },
            "name": {
                "type": "STRING",
                "description": "Event/person name."
            },
            "date": {
                "type": "STRING",
                "description": "Date in YYYY-MM-DD format."
            },
        },
        "required": ["action"],
    },
}

_DATES_FILE = Path.home() / ".jarvis_important_dates.json"


def _load_dates() -> dict:
    """Load important dates."""
    if not _DATES_FILE.exists():
        return {"birthdays": {}, "holidays": {}}
    
    try:
        with open(_DATES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"birthdays": {}, "holidays": {}}


def _save_dates(data: dict) -> None:
    """Save important dates."""
    try:
        with open(_DATES_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _add_birthday(name: str, date: str) -> str:
    """Add a birthday."""
    try:
        # Validate date
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return "Invalid date format. Use YYYY-MM-DD (e.g., 2025-05-15)"
    
    data = _load_dates()
    data["birthdays"][name] = date
    _save_dates(data)
    
    return f"✓ Birthday added for {name} on {date}"


def _list_dates() -> str:
    """List upcoming birthdays and holidays."""
    data = _load_dates()
    today = datetime.now().date()
    
    result = "📅 Important Dates:\n\n"
    
    # Birthdays
    if data.get("birthdays"):
        result += "🎂 Birthdays:\n"
        for name, date_str in data["birthdays"].items():
            try:
                bday = datetime.strptime(date_str, "%Y-%m-%d").date()
                this_year = bday.replace(year=today.year)
                if this_year < today:
                    this_year = bday.replace(year=today.year + 1)
                
                days_left = (this_year - today).days
                result += f"  • {name}: {days_left} days ({date_str})\n"
            except Exception:
                pass
    
    # Holidays
    if data.get("holidays"):
        result += "\n🎉 Holidays:\n"
        for name, date_str in data["holidays"].items():
            result += f"  • {name}: {date_str}\n"
    
    return result if len(result) > 20 else "No important dates saved."


def _countdown(event: str) -> str:
    """Countdown to an event."""
    try:
        event_date = datetime.strptime(event, "%Y-%m-%d").date()
    except ValueError:
        return "Invalid date format. Use YYYY-MM-DD"
    
    today = datetime.now().date()
    delta = event_date - today
    
    if delta.days < 0:
        return f"Event was {-delta.days} days ago."
    
    days = delta.days
    result = f"⏳ Countdown:\n"
    result += f"  Days: {days}\n"
    result += f"  Weeks: {days // 7}\n"
    result += f"  Months: ~{days // 30}\n"
    
    return result


def _work_days(from_date: str, to_date: str) -> str:
    """Calculate work days between two dates."""
    try:
        start = datetime.strptime(from_date, "%Y-%m-%d").date()
        end = datetime.strptime(to_date, "%Y-%m-%d").date()
    except ValueError:
        return "Invalid date format. Use YYYY-MM-DD"
    
    if start > end:
        start, end = end, start
    
    work_days = 0
    current = start
    
    while current <= end:
        if current.weekday() < 5:  # Monday=0, Friday=4
            work_days += 1
        current += timedelta(days=1)
    
    total_days = (end - start).days + 1
    
    return f"📊 Work Days:\n  Total: {total_days} days\n  Work days: {work_days}"


def _days_until(event: str) -> str:
    """Days until an event."""
    try:
        event_date = datetime.strptime(event, "%Y-%m-%d").date()
    except ValueError:
        return "Invalid date format. Use YYYY-MM-DD"
    
    today = datetime.now().date()
    delta = (event_date - today).days
    
    if delta < 0:
        return f"Event was {-delta} days ago."
    elif delta == 0:
        return "Event is TODAY!"
    else:
        return f"📆 {delta} days until {event}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute date command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        name = parameters.get("name", "").strip()
        date = parameters.get("date", "").strip()
        
        if action == "add_birthday":
            if not name or not date:
                return outcome.failed("datas", "need name and date")
            result = _add_birthday(name, date)
        elif action == "list_dates":
            result = _list_dates()
        elif action == "countdown":
            if not date:
                return outcome.failed("datas", "need date")
            result = _countdown(date)
        elif action == "work_days":
            # Parse "from to" format
            if not name or not date:
                return outcome.failed("datas", "need two dates")
            result = _work_days(name, date)
        elif action == "days_until":
            if not date:
                return outcome.failed("datas", "need date")
            result = _days_until(date)
        else:
            return outcome.failed("datas", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("datas", action=action)
    
    except Exception as e:
        return outcome.failed("datas", str(e))
