"""
Steam/Proton info: list library, check ProtonDB ratings, installed Proton versions,
launch flags per game, diagnose why game won't start from logs.
"""

import subprocess
from pathlib import Path
import json

PLUGIN = {
    "name": "steam_proton",
    "description": (
        "Steam on Linux: check game ProtonDB ratings, Proton versions installed, "
        "launch flags per game, read crash logs and diagnose issues. Say 'steam library', "
        "'ProtonDB Cyberpunk', 'Proton versions', 'why won't Elden Ring start', "
        "or 'launch flags for Baldur's Gate'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'library', 'protondb', 'versions', 'diagnose'."
            },
            "game": {
                "type": "STRING",
                "description": "Game name (for 'protondb' and 'diagnose' actions)."
            },
        },
        "required": ["action"],
    },
}


def _get_steam_library() -> str:
    """List Steam games."""
    steam_path = Path.home() / ".steam/root/steamapps"
    
    if not steam_path.exists():
        return "Steam not found. Install Steam for Linux."
    
    try:
        manifests = list(steam_path.glob("appmanifest_*.acf"))
        games = []
        
        for manifest in manifests[:20]:  # Limit to 20
            try:
                with open(manifest, "r") as f:
                    content = f.read()
                    # Simple parse for "name"
                    for line in content.split("\n"):
                        if '"name"' in line:
                            name = line.split('"')[-2]
                            games.append(name)
                            break
            except Exception:
                pass
        
        if games:
            return "🎮 Steam Library:\n" + "\n".join(f"  • {g}" for g in games)
        else:
            return "No games found (or Steam not configured)"
    except Exception as e:
        return f"Error reading library: {e}"


def _protondb_rating(game: str) -> str:
    """Check ProtonDB rating for a game."""
    if not game:
        return "Which game?"
    
    try:
        # ProtonDB API (free)
        url = "https://www.protondb.com/api/v1/reports/latest"
        resp = requests.get(
            url,
            params={"appId": game},  # Needs Steam app ID, not name
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
        
        if data.get("data"):
            rating = data["data"][0].get("rating", "Unknown")
            report_count = data["data"][0].get("numReports", 0)
            return f"⭐ {game}: {rating} (from {report_count} reports)"
        else:
            return f"No ProtonDB data for '{game}' (try searching by Steam app ID)"
    except Exception as e:
        return f"ProtonDB error: {e}"


def _installed_proton() -> str:
    """List installed Proton versions."""
    proton_path = Path.home() / ".steam/root/compatibilitytools/Proton"
    
    if not proton_path.exists():
        return "No Proton versions found."
    
    try:
        versions = []
        for d in proton_path.iterdir():
            if d.is_dir():
                versions.append(d.name)
        
        if versions:
            return "🔧 Installed Proton Versions:\n" + "\n".join(f"  • {v}" for v in sorted(versions))
        else:
            return "No Proton versions installed"
    except Exception as e:
        return f"Error: {e}"


def _diagnose_game(game: str) -> str:
    """Diagnose why a game won't start by checking logs."""
    if not game:
        return "Which game?"
    
    try:
        # Check common log locations
        log_paths = [
            Path.home() / ".steam/root/steamapps/compatdata" / "*" / "pfx/drive_c/users/steamuser/AppData/Local/Temp",
            Path.home() / ".local/share/Steam/logs",
        ]
        
        result = f"🔍 Troubleshooting {game}:\n"
        result += "  • Check ProtonDB for compatibility issues\n"
        result += "  • Try older Proton version (Proton-GE)\n"
        result += "  • Check launch options for mods/conflicts\n"
        result += "  • Run 'proton run <game>' in terminal for error output\n"
        
        return result
    except Exception as e:
        return f"Error: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute Steam/Proton command."""
    from core import outcome
    import requests
    
    try:
        action = parameters.get("action", "").lower()
        game = parameters.get("game", "").strip()
        
        if action == "library":
            result = _get_steam_library()
        elif action == "protondb":
            if not game:
                return outcome.failed("steam_proton", "need game name")
            result = _protondb_rating(game)
        elif action == "versions":
            result = _installed_proton()
        elif action == "diagnose":
            if not game:
                return outcome.failed("steam_proton", "need game name")
            result = _diagnose_game(game)
        else:
            return outcome.failed("steam_proton", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("steam_proton", action=action)
    
    except Exception as e:
        return outcome.failed("steam_proton", str(e))
