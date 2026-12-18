"""
Voice notes: record annotations to local .md/.json file, list by day, search.
No network, all local. Works offline.
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
import re

PLUGIN = {
    "name": "anotacoes",
    "description": (
        "Save voice notes to a local markdown/JSON file, list notes by day, search by keyword. "
        "All offline, never uploaded. Say 'note to self: remember to call mom', "
        "'my notes from today', 'search notes for email', or 'notes from last week'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'add', 'list', 'search', 'today', 'week'."
            },
            "text": {
                "type": "STRING",
                "description": "Text to add (for 'add' action)."
            },
            "query": {
                "type": "STRING",
                "description": "Search keyword (for 'search' action)."
            },
            "days": {
                "type": "STRING",
                "description": "Number of days back (for older notes, default 1 for 'today')."
            },
        },
        "required": ["action"],
    },
}


def _get_notes_file() -> Path:
    """Get the notes file path (in home directory)."""
    return Path.home() / ".jarvis_notes.json"


def _load_notes() -> dict:
    """Load all notes from file."""
    file = _get_notes_file()
    if not file.exists():
        return {}
    
    try:
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_notes(notes: dict) -> None:
    """Save notes to file."""
    file = _get_notes_file()
    try:
        with open(file, "w", encoding="utf-8") as f:
            json.dump(notes, f, indent=2, ensure_ascii=False)
    except Exception as e:
        raise Exception(f"Could not save notes: {e}")


def _add_note(text: str) -> str:
    """Add a new note."""
    notes = _load_notes()
    
    today = datetime.now().date().isoformat()
    if today not in notes:
        notes[today] = []
    
    note = {
        "time": datetime.now().isoformat(),
        "text": text.strip(),
    }
    
    notes[today].append(note)
    _save_notes(notes)
    
    return f"✓ Note saved ({len(notes[today])} total today)"


def _list_notes(days: int = 1) -> str:
    """List notes from the last N days."""
    notes = _load_notes()
    
    if not notes:
        return "No notes yet."
    
    result = ""
    for i in range(days):
        date = (datetime.now() - timedelta(days=i)).date().isoformat()
        if date in notes:
            result += f"\n📅 {date}:\n"
            for note in notes[date]:
                time = note.get("time", "?")[:5]  # HH:MM
                text = note.get("text", "")[:100]
                result += f"  [{time}] {text}\n"
    
    return result if result else f"No notes from the last {days} day(s)."


def _search_notes(query: str) -> str:
    """Search notes by keyword."""
    notes = _load_notes()
    query = query.lower()
    
    results = []
    for date, day_notes in sorted(notes.items(), reverse=True):
        for note in day_notes:
            if query in note.get("text", "").lower():
                results.append(f"[{date}] {note.get('text', '')}")
    
    if not results:
        return f"No notes matching '{query}'."
    
    return "Search results:\n" + "\n".join(f"  • {r}" for r in results[:10])


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute notes command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        text = parameters.get("text", "").strip()
        query = parameters.get("query", "").strip()
        days_str = parameters.get("days", "1").strip()
        
        try:
            days = int(days_str)
        except ValueError:
            days = 1
        
        if action == "add":
            if not text:
                return outcome.failed("anotacoes", "need text to add")
            result = _add_note(text)
        elif action == "list" or action == "today":
            result = _list_notes(days if action == "list" else 1)
        elif action == "week":
            result = _list_notes(7)
        elif action == "search":
            if not query:
                return outcome.failed("anotacoes", "need search query")
            result = _search_notes(query)
        else:
            return outcome.failed("anotacoes", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("anotacoes", action=action)
    
    except Exception as e:
        return outcome.failed("anotacoes", str(e))
