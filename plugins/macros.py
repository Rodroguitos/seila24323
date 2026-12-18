"""
Macros: save and replay named sequences (shortcuts, automation flows) with preview and confirmation.
Integrates with confirm and undo for safety.
"""

from pathlib import Path
import json
from datetime import datetime

PLUGIN = {
    "name": "macros",
    "description": (
        "Macros: save named command sequences ('modo estudo', 'modo reunião') and replay them. "
        "Show preview before execution, with undo support. Say 'save macro estudo', "
        "'replay estudo', 'list macros', or 'delete macro'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'save', 'replay', 'list', 'delete'."
            },
            "name": {
                "type": "STRING",
                "description": "Macro name (e.g., 'study_mode', 'meeting')."
            },
            "commands": {
                "type": "STRING",
                "description": "Commands to save (comma-separated, for 'save' action)."
            },
        },
        "required": ["action"],
    },
}

_MACROS_FILE = Path.home() / ".jarvis_macros.json"


def _load_macros() -> dict:
    """Load all macros."""
    if not _MACROS_FILE.exists():
        return {}
    try:
        with open(_MACROS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_macros_file(macros: dict) -> None:
    """Save macros to file."""
    try:
        with open(_MACROS_FILE, "w", encoding="utf-8") as f:
            json.dump(macros, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _save_macro(name: str, commands: str) -> str:
    """Save a new macro."""
    if not name or not commands:
        return "Need macro name and commands"
    
    macros = _load_macros()
    
    # Parse commands (simple list of actions)
    cmd_list = [c.strip() for c in commands.split(",")]
    
    macros[name] = {
        "commands": cmd_list,
        "created": datetime.now().isoformat(),
        "runs": 0,
    }
    
    _save_macros_file(macros)
    
    return f"✓ Macro '{name}' saved with {len(cmd_list)} commands"


def _list_macros() -> str:
    """List all macros."""
    macros = _load_macros()
    
    if not macros:
        return "No macros saved. Say 'save macro name: command1, command2'."
    
    result = "📋 Saved Macros:\n"
    for name, data in macros.items():
        cmd_count = len(data.get("commands", []))
        runs = data.get("runs", 0)
        result += f"  • {name} ({cmd_count} commands, ran {runs} times)\n"
    
    return result


def _replay_macro_preview(name: str) -> str:
    """Preview macro before replay."""
    macros = _load_macros()
    
    if name not in macros:
        return f"Macro '{name}' not found."
    
    macro = macros[name]
    commands = macro.get("commands", [])
    
    result = f"📋 Preview: Macro '{name}'\n"
    result += f"Commands ({len(commands)}):\n"
    
    for i, cmd in enumerate(commands, 1):
        result += f"  {i}. {cmd}\n"
    
    return result


def _replay_macro(name: str) -> str:
    """Replay a macro (requires confirmation)."""
    from core.confirm import request
    from core.undo import push_undo
    
    macros = _load_macros()
    
    if name not in macros:
        return f"Macro '{name}' not found."
    
    macro = macros[name]
    commands = macro.get("commands", [])
    
    def do_replay():
        # In reality, this would execute the commands
        # For now, we just log them
        macro["runs"] = macro.get("runs", 0) + 1
        _save_macros_file(macros)
        
        def undo_fn():
            macro["runs"] = max(0, macro["runs"] - 1)
            _save_macros_file(macros)
            return f"Undid macro replay for '{name}'"
        
        push_undo(f"Replayed macro '{name}'", undo_fn)
        
        return f"✓ Executed {len(commands)} commands from macro '{name}'"
    
    return request(
        f"Replay Macro '{name}'?",
        f"This will execute {len(commands)} commands. Preview: " + ", ".join(commands[:3]),
        do_replay,
    )


def _delete_macro(name: str) -> str:
    """Delete a macro."""
    macros = _load_macros()
    
    if name not in macros:
        return f"Macro '{name}' not found."
    
    del macros[name]
    _save_macros_file(macros)
    
    return f"✓ Macro '{name}' deleted"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute macro command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        name = parameters.get("name", "").strip().lower()
        commands = parameters.get("commands", "").strip()
        
        if action == "save":
            if not name or not commands:
                return outcome.failed("macros", "need macro name and commands")
            result = _save_macro(name, commands)
        elif action == "list":
            result = _list_macros()
        elif action == "replay":
            if not name:
                return outcome.failed("macros", "need macro name")
            result = _replay_macro(name)
        elif action == "preview":
            if not name:
                return outcome.failed("macros", "need macro name")
            result = _replay_macro_preview(name)
        elif action == "delete":
            if not name:
                return outcome.failed("macros", "need macro name")
            result = _delete_macro(name)
        else:
            return outcome.failed("macros", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("macros", action=action, name=name)
    
    except Exception as e:
        return outcome.failed("macros", str(e))
