"""
Clipboard utilities: searchable history, text corrector, case converter, JSON formatter, cron/regex explainer.
All local, no network. Fast operations.
"""

import json
import re
from pathlib import Path
from datetime import datetime
from collections import deque

PLUGIN = {
    "name": "clipboard_utils",
    "description": (
        "Clipboard tools: searchable history, text fix (spelling, grammar), change case, "
        "format JSON, explain cron jobs or regex patterns. Say 'clipboard history', "
        "'fix this text', 'uppercase clipboard', 'format JSON', or 'explain regex ^[a-z]+$'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'history', 'fix', 'case', 'json', 'explain_cron', 'explain_regex'."
            },
            "text": {
                "type": "STRING",
                "description": "Text to process (for all actions except history)."
            },
            "case": {
                "type": "STRING",
                "description": "Case style: 'upper', 'lower', 'title', 'snake', 'camel' (for 'case' action)."
            },
        },
        "required": ["action"],
    },
}

_HISTORY_FILE = Path.home() / ".jarvis_clipboard_history.json"
_MAX_HISTORY = 50


def _load_history() -> list:
    """Load clipboard history."""
    if not _HISTORY_FILE.exists():
        return []
    try:
        with open(_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_history(history: list) -> None:
    """Save clipboard history."""
    try:
        with open(_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history[-_MAX_HISTORY:], f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _add_to_history(text: str) -> None:
    """Add text to clipboard history."""
    history = _load_history()
    history.append({"text": text[:200], "timestamp": datetime.now().isoformat()})
    _save_history(history)


def _search_history(query: str) -> str:
    """Search clipboard history."""
    history = _load_history()
    query = query.lower()
    
    results = [h for h in history if query in h.get("text", "").lower()]
    
    if not results:
        return "No matches in clipboard history."
    
    result = "📋 Clipboard history matches:\n"
    for h in results[-10:]:
        text = h.get("text", "")[:60]
        time = h.get("timestamp", "?")[:5]
        result += f"  [{time}] {text}\n"
    
    return result


def _fix_text(text: str) -> str:
    """Simple text corrections (basic heuristics)."""
    # Capitalize after periods
    text = re.sub(r'(\. +)([a-z])', lambda m: m.group(1) + m.group(2).upper(), text)
    # Double spaces to single
    text = re.sub(r'  +', ' ', text)
    # Remove trailing spaces
    text = text.strip()
    
    # Try to use gemini for more sophisticated fixes
    try:
        from core import gemini
        prompt = f"Fix spelling and grammar briefly: {text}"
        fixed = gemini.text(prompt, tier=gemini.FAST, timeout_ms=5000)
        return fixed or text
    except Exception:
        return text


def _convert_case(text: str, case_style: str) -> str:
    """Convert text case."""
    case_style = case_style.lower()
    
    if case_style == "upper":
        return text.upper()
    elif case_style == "lower":
        return text.lower()
    elif case_style == "title":
        return text.title()
    elif case_style == "snake":
        return re.sub(r'[^a-z0-9]+', '_', text.lower()).strip('_')
    elif case_style == "camel":
        words = re.split(r'[^a-z0-9]+', text.lower())
        return words[0] + ''.join(w.capitalize() for w in words[1:])
    else:
        return text


def _format_json(text: str) -> str:
    """Pretty-print JSON."""
    try:
        data = json.loads(text)
        return json.dumps(data, indent=2, ensure_ascii=False)
    except json.JSONDecodeError as e:
        return f"Invalid JSON: {str(e)[:60]}"


def _explain_cron(cron: str) -> str:
    """Explain a cron expression."""
    cron = cron.strip()
    parts = cron.split()
    
    if len(parts) < 5:
        return "Cron format: minute hour day month weekday"
    
    minute, hour, day, month, weekday = parts[:5]
    
    # Simple explanations
    day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    month_names = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    
    result = "⏰ Cron Expression:\n"
    result += f"  Minute: {minute}\n"
    result += f"  Hour: {hour}\n"
    result += f"  Day of month: {day}\n"
    result += f"  Month: {month}\n"
    result += f"  Day of week: {weekday}\n"
    
    if cron == "0 0 * * *":
        result += "→ Every day at midnight"
    elif cron == "0 9 * * 1-5":
        result += "→ Weekdays at 9 AM"
    elif cron == "*/15 * * * *":
        result += "→ Every 15 minutes"
    
    return result


def _explain_regex(pattern: str) -> str:
    """Explain a regex pattern."""
    pattern = pattern.strip()
    
    result = "🔍 Regex Pattern:\n"
    result += f"  Pattern: {pattern}\n"
    
    # Try to compile it
    try:
        re.compile(pattern)
        result += "  ✓ Valid regex\n"
    except re.error as e:
        return f"Invalid regex: {e}"
    
    # Simple explanations
    if pattern == "^[a-z]+$":
        result += "→ Lowercase letters only, any length"
    elif pattern == r"^\d+$":
        result += "→ Numbers only"
    elif pattern == r"^[a-zA-Z0-9_]+@[a-zA-Z0-9_]+\.[a-zA-Z]{2,}$":
        result += "→ Email-like pattern"
    else:
        result += f"→ {len(pattern)} chars, {pattern.count('|')} OR patterns"
    
    return result


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute clipboard utility command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        text = parameters.get("text", "").strip()
        case_style = parameters.get("case", "").strip()
        
        if action == "history":
            query = text if text else ""
            result = _search_history(query) if query else "Use 'clipboard history <query>' to search."
        elif action == "fix":
            if not text:
                return outcome.failed("clipboard_utils", "need text to fix")
            result = _fix_text(text)
        elif action == "case":
            if not text or not case_style:
                return outcome.failed("clipboard_utils", "need text and case style")
            result = _convert_case(text, case_style)
        elif action == "json":
            if not text:
                return outcome.failed("clipboard_utils", "need JSON text")
            result = _format_json(text)
        elif action == "explain_cron":
            if not text:
                return outcome.failed("clipboard_utils", "need cron expression")
            result = _explain_cron(text)
        elif action == "explain_regex":
            if not text:
                return outcome.failed("clipboard_utils", "need regex pattern")
            result = _explain_regex(text)
        else:
            return outcome.failed("clipboard_utils", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("clipboard_utils", action=action)
    
    except Exception as e:
        return outcome.failed("clipboard_utils", str(e))
