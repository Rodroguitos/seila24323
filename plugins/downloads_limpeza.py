"""
Downloads cleanup: group files by type/date, preview, confirm, then organize with undo.
Uses shutil for safe moves, never deletes. Shows preview first.
"""

import os
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict

PLUGIN = {
    "name": "downloads_limpeza",
    "description": (
        "Organize Downloads folder by file type or date. Preview changes, confirm, then move "
        "with undo support. Never deletes files. Say 'organize downloads by type', "
        "'group by date', 'show preview', or 'undo last cleanup'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'preview_type', 'preview_date', 'apply_type', 'apply_date', 'undo'."
            },
            "days_old": {
                "type": "STRING",
                "description": "Group files older than N days (for date-based, default 30)."
            },
        },
        "required": ["action"],
    },
}


def _get_downloads_dir() -> Path:
    """Get Downloads folder path."""
    return Path.home() / "Downloads"


def _group_by_type(downloads_dir: Path) -> dict:
    """Group files by extension."""
    groups = defaultdict(list)
    
    try:
        for file in downloads_dir.iterdir():
            if file.is_file():
                ext = file.suffix.lower() or "no_extension"
                groups[ext].append(file)
    except Exception:
        pass
    
    return groups


def _group_by_date(downloads_dir: Path, days_threshold: int = 30) -> dict:
    """Group files by age: recent vs old."""
    cutoff = datetime.now() - timedelta(days=days_threshold)
    groups = {"recent": [], "old": []}
    
    try:
        for file in downloads_dir.iterdir():
            if file.is_file():
                mtime = datetime.fromtimestamp(file.stat().st_mtime)
                if mtime > cutoff:
                    groups["recent"].append(file)
                else:
                    groups["old"].append(file)
    except Exception:
        pass
    
    return groups


def _preview_type_organization(downloads_dir: Path) -> str:
    """Show preview of type-based organization."""
    groups = _group_by_type(downloads_dir)
    
    if not groups:
        return "No files in Downloads."
    
    result = "📋 Preview: Organize by Type\n"
    for ext, files in sorted(groups.items()):
        result += f"  📁 {ext}/\n"
        for f in files[:3]:
            result += f"    • {f.name}\n"
        if len(files) > 3:
            result += f"    ... and {len(files) - 3} more\n"
    
    return result


def _preview_date_organization(downloads_dir: Path, days: int = 30) -> str:
    """Show preview of date-based organization."""
    groups = _group_by_date(downloads_dir, days)
    
    result = f"📋 Preview: Organize by Date (< {days} days = recent)\n"
    for category, files in groups.items():
        result += f"  📁 {category}/ ({len(files)} files)\n"
        for f in files[:2]:
            result += f"    • {f.name}\n"
        if len(files) > 2:
            result += f"    ... and {len(files) - 2} more\n"
    
    return result


def _apply_type_organization(downloads_dir: Path, player=None) -> str:
    """Apply type-based organization (requires confirmation)."""
    from core.confirm import request
    from core.undo import push_undo
    
    groups = _group_by_type(downloads_dir)
    if not groups:
        return "No files to organize."
    
    def do_organize():
        moves = []
        for ext, files in groups.items():
            folder = downloads_dir / ext.lstrip(".")
            folder.mkdir(exist_ok=True)
            
            for file in files:
                dest = folder / file.name
                try:
                    shutil.move(str(file), str(dest))
                    moves.append((file, dest))
                except Exception as e:
                    return f"Error moving {file.name}: {e}"
        
        # Register undo
        def undo_fn():
            for src, dst in moves:
                try:
                    shutil.move(str(dst), str(src))
                except Exception:
                    pass
            return f"Undid organization of {len(moves)} files"
        
        push_undo(f"Organized downloads by type ({len(moves)} files)", undo_fn)
        return f"✓ Organized {len(moves)} files by type"
    
    return request(
        "Organize Downloads by Type?",
        f"This will create folders for each file type and move {sum(len(f) for f in groups.values())} files.",
        do_organize,
    )


def _apply_date_organization(downloads_dir: Path, days: int = 30, player=None) -> str:
    """Apply date-based organization (requires confirmation)."""
    from core.confirm import request
    from core.undo import push_undo
    
    groups = _group_by_date(downloads_dir, days)
    total_files = sum(len(files) for files in groups.values())
    
    if total_files == 0:
        return "No files to organize."
    
    def do_organize():
        moves = []
        for category, files in groups.items():
            folder = downloads_dir / category
            folder.mkdir(exist_ok=True)
            
            for file in files:
                dest = folder / file.name
                try:
                    shutil.move(str(file), str(dest))
                    moves.append((file, dest))
                except Exception as e:
                    return f"Error moving {file.name}: {e}"
        
        def undo_fn():
            for src, dst in moves:
                try:
                    shutil.move(str(dst), str(src))
                except Exception:
                    pass
            return f"Undid organization of {len(moves)} files"
        
        push_undo(f"Organized downloads by date ({len(moves)} files)", undo_fn)
        return f"✓ Organized {len(moves)} files by date"
    
    return request(
        "Organize Downloads by Date?",
        f"This will create 'recent' and 'old' folders and move {total_files} files.",
        do_organize,
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute downloads cleanup command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        days_str = parameters.get("days_old", "30").strip()
        
        try:
            days = int(days_str)
        except ValueError:
            days = 30
        
        downloads_dir = _get_downloads_dir()
        if not downloads_dir.exists():
            return outcome.failed("downloads_limpeza", "Downloads folder not found")
        
        if action == "preview_type":
            result = _preview_type_organization(downloads_dir)
        elif action == "preview_date":
            result = _preview_date_organization(downloads_dir, days)
        elif action == "apply_type":
            result = _apply_type_organization(downloads_dir, player)
        elif action == "apply_date":
            result = _apply_date_organization(downloads_dir, days, player)
        elif action == "undo":
            from core.undo import undo_last
            result = undo_last()
        else:
            return outcome.failed("downloads_limpeza", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("downloads_limpeza", action=action)
    
    except Exception as e:
        return outcome.failed("downloads_limpeza", str(e))
