"""
Minecraft: launcher shortcuts, mod manager (Forge/Fabric), server info, dimension teleports.
"""

from pathlib import Path
import json
import subprocess

PLUGIN = {
    "name": "minecraft",
    "description": (
        "Minecraft tools: launcher shortcuts, mod manager info (Forge/Fabric), server connections, "
        "dimension teleports, skin preview. Say 'launch Minecraft', 'install Fabric mods', "
        "'connect to server', or 'teleport to Nether'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'launch', 'mod_loader', 'servers', 'teleport'.",
            },
            "mod_type": {
                "type": "STRING",
                "description": "Forge or Fabric (for 'mod_loader' action).",
            },
            "destination": {
                "type": "STRING",
                "description": "Nether, End, Overworld (for 'teleport' action).",
            },
        },
        "required": ["action"],
    },
}

_MC_DIR = Path.home() / ".minecraft"


def _launch_minecraft() -> str:
    """Launch Minecraft launcher."""
    launchers = [
        Path.home() / ".minecraft/launcher",
        Path("/opt/minecraft-launcher/launcher"),
        "minecraft-launcher",
    ]
    
    for launcher in launchers:
        try:
            if isinstance(launcher, Path) and launcher.exists():
                subprocess.Popen([str(launcher)])
                return "🎮 Minecraft Launcher starting..."
            elif isinstance(launcher, str):
                subprocess.Popen([launcher])
                return "🎮 Minecraft Launcher starting..."
        except Exception:
            pass
    
    return "Could not find Minecraft Launcher. Install from minecraft.net"


def _mod_loader_info(mod_type: str = None) -> str:
    """Check mod loader installation (Forge/Fabric)."""
    if not mod_type:
        mod_type = "Forge"
    
    mod_type = mod_type.lower()
    
    mods_path = _MC_DIR / "mods"
    
    if not mods_path.exists():
        return f"No mods folder found. Create {mods_path} to add mods."
    
    try:
        mods = list(mods_path.glob("*.jar"))
        
        if not mods:
            return f"No mods installed. Add .jar files to {mods_path}"
        
        # Simple info
        result = f"🔧 {mod_type.title()} Mods Installed: {len(mods)}\n"
        for mod in mods[:10]:  # Show first 10
            result += f"  • {mod.stem}\n"
        
        if len(mods) > 10:
            result += f"  ... and {len(mods) - 10} more"
        
        return result
    except Exception as e:
        return f"Error reading mods: {e}"


def _server_list() -> str:
    """List saved servers."""
    servers_file = _MC_DIR / "servers.dat"
    
    if not servers_file.exists():
        return "No servers saved. Connect to a server in-game to save it."
    
    try:
        with open(servers_file, "rb") as f:
            # NBT format - simplified (would need nbt library for full parsing)
            pass
    except Exception:
        pass
    
    return "📡 Check saved servers in-game menu (Multiplayer tab)"


def _teleport_dimension(destination: str = "nether") -> str:
    """Suggest teleport command to dimension."""
    destination = destination.lower().strip()
    
    commands = {
        "nether": "/execute in minecraft:the_nether run tp @s 0 100 0",
        "end": "/execute in minecraft:the_end run tp @s 0 100 0",
        "overworld": "/tp @s 0 100 0",
    }
    
    cmd = commands.get(destination, f"Unknown dimension: {destination}")
    
    return f"⚡ Teleport Command ({destination}):\n{cmd}\n\n(Use in-game with cheats enabled)"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute Minecraft command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        mod_type = parameters.get("mod_type", "Forge").strip()
        destination = parameters.get("destination", "nether").strip()
        
        if action == "launch":
            result = _launch_minecraft()
        elif action == "mod_loader":
            result = _mod_loader_info(mod_type)
        elif action == "servers":
            result = _server_list()
        elif action == "teleport":
            if not destination:
                return outcome.failed("minecraft", "need destination")
            result = _teleport_dimension(destination)
        else:
            return outcome.failed("minecraft", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("minecraft", action=action)
    
    except Exception as e:
        return outcome.failed("minecraft", str(e))
