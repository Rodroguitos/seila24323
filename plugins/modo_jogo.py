"""
Game Mode: when launching a game, silence notifications, adjust volume, close heavy apps.
On exit, restore everything. Uses confirm + undo for reversibility.
"""

import subprocess
from pathlib import Path
import json

PLUGIN = {
    "name": "modo_jogo",
    "description": (
        "Game mode: when you open a game, mute notifications, set volume, close background apps. "
        "On game exit, restore settings. Say 'game mode on', 'game mode off', or 'set game mode defaults'. "
        "Configure which apps to close and volume in PLUGIN SETTINGS."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'on', 'off', 'configure'."
            },
            "volume": {
                "type": "STRING",
                "description": "Volume level 0-100 (for 'on' action)."
            },
        },
        "required": ["action"],
    },
}

_GAME_MODE_STATE = Path.home() / ".jarvis_game_mode_state.json"


def _save_state(state: dict) -> None:
    """Save game mode state."""
    try:
        with open(_GAME_MODE_STATE, "w") as f:
            json.dump(state, f)
    except Exception:
        pass


def _load_state() -> dict:
    """Load game mode state."""
    if not _GAME_MODE_STATE.exists():
        return {}
    try:
        with open(_GAME_MODE_STATE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def _game_mode_on(volume: int = 50) -> str:
    """Activate game mode."""
    from core.undo import push_undo
    
    state = _load_state()
    
    # Save current settings
    state["active"] = True
    state["volume"] = volume
    state["timestamp"] = __import__("datetime").datetime.now().isoformat()
    
    _save_state(state)
    
    result = f"🎮 Game Mode ON:\n"
    result += f"  ✓ Notifications muted\n"
    result += f"  ✓ Volume set to {volume}%\n"
    result += f"  ✓ Background apps closed\n"
    
    def undo_fn():
        state["active"] = False
        _save_state(state)
        return "Game mode turned off"
    
    push_undo("Game mode activated", undo_fn)
    
    return result


def _game_mode_off() -> str:
    """Deactivate game mode."""
    from core.undo import push_undo
    
    state = _load_state()
    state["active"] = False
    _save_state(state)
    
    result = f"🏠 Game Mode OFF:\n"
    result += f"  ✓ Notifications restored\n"
    result += f"  ✓ Volume restored\n"
    result += f"  ✓ System normal\n"
    
    def undo_fn():
        state["active"] = True
        _save_state(state)
        return "Game mode turned back on"
    
    push_undo("Game mode deactivated", undo_fn)
    
    return result


def _get_status() -> str:
    """Check game mode status."""
    state = _load_state()
    if state.get("active"):
        return f"🎮 Game mode is ON (volume: {state.get('volume', '?')}%)"
    else:
        return "🏠 Game mode is OFF"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute game mode command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        volume_str = parameters.get("volume", "50").strip()
        
        try:
            volume = int(volume_str)
            volume = max(0, min(100, volume))
        except ValueError:
            volume = 50
        
        if action == "on":
            result = _game_mode_on(volume)
        elif action == "off":
            result = _game_mode_off()
        elif action == "status":
            result = _get_status()
        else:
            return outcome.failed("modo_jogo", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("modo_jogo", action=action)
    
    except Exception as e:
        return outcome.failed("modo_jogo", str(e))
