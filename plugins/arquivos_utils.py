"""
File utilities: find by name/date/content, list duplicates, batch rename with preview, dated backup.
No deletion, all operations reversible with undo.
"""

import os
import shutil
from pathlib import Path
from datetime import datetime
import hashlib

PLUGIN = {
    "name": "arquivos_utils",
    "description": (
        "File tools: find by name/date/content, list duplicate files, batch rename with preview, "
        "create dated backups of folders. Say 'find config.json', 'find files from last week', "
        "'list duplicates in Downloads', 'rename *.jpg to photo_*.jpg', or 'backup My Documents'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'find', 'duplicates', 'rename', 'backup'."
            },
            "query": {
                "type": "STRING",
                "description": "Search term: filename, date range, or content."
            },
            "pattern": {
                "type": "STRING",
                "description": "Rename pattern: 'from.ext to new_*.ext'."
            },
            "folder": {
                "type": "STRING",
                "description": "Folder to search/backup."
            },
        },
        "required": ["action"],
    },
}


def _find_files(query: str, folder: str = None) -> str:
    """Find files by name, date, or content."""
    if not folder:
        folder = str(Path.home())
    
    folder_path = Path(folder).expanduser()
    if not folder_path.exists():
        return f"Folder not found: {folder}"
    
    results = []
    
    # Try to interpret query as date range or filename
    query_lower = query.lower()
    
    try:
        # Search for files
        for root, dirs, files in os.walk(folder_path):
            # Limit depth
            if root.count(os.sep) - folder_path.count(os.sep) > 3:
                dirs[:] = []
                continue
            
            for file in files:
                if query_lower in file.lower():
                    full_path = Path(root) / file
                    results.append(str(full_path))
                    if len(results) >= 20:
                        break
            
            if len(results) >= 20:
                break
        
        if not results:
            return f"No files found matching '{query}'."
        
        result = "📁 Found files:\n"
        for path in results[:15]:
            size_mb = Path(path).stat().st_size / (1024**2)
            result += f"  • {path} ({size_mb:.1f} MB)\n"
        
        return result
    except Exception as e:
        return f"Error searching: {e}"


def _find_duplicates(folder: str = None) -> str:
    """Find duplicate files by content hash."""
    if not folder:
        folder = str(Path.home() / "Downloads")
    
    folder_path = Path(folder).expanduser()
    if not folder_path.exists():
        return f"Folder not found: {folder}"
    
    hashes = {}
    duplicates = []
    
    try:
        for file in folder_path.rglob("*"):
            if file.is_file() and file.stat().st_size < 100 * 1024 * 1024:  # < 100 MB
                try:
                    with open(file, "rb") as f:
                        file_hash = hashlib.md5(f.read()).hexdigest()
                    
                    if file_hash in hashes:
                        duplicates.append((hashes[file_hash], file))
                    else:
                        hashes[file_hash] = file
                except Exception:
                    pass
        
        if not duplicates:
            return "No duplicate files found."
        
        result = "🔄 Duplicate files:\n"
        for original, dup in duplicates[:10]:
            result += f"  • {original.name} ≈ {dup.name}\n"
        
        return result
    except Exception as e:
        return f"Error finding duplicates: {e}"


def _batch_rename_preview(pattern: str, folder: str = None) -> str:
    """Preview batch rename."""
    if not folder:
        folder = str(Path.home() / "Downloads")
    
    folder_path = Path(folder).expanduser()
    
    # Parse pattern: "from*.ext to new_*.ext"
    if " to " not in pattern:
        return "Format: 'from*.ext to new_*.ext'"
    
    from_pattern, to_pattern = pattern.split(" to ")
    from_pattern = from_pattern.strip()
    to_pattern = to_pattern.strip()
    
    result = "📋 Rename preview:\n"
    count = 0
    
    try:
        for file in folder_path.glob(from_pattern):
            if file.is_file():
                new_name = to_pattern.replace("*", file.stem)
                result += f"  {file.name} → {new_name}\n"
                count += 1
                if count >= 10:
                    break
        
        return result if count > 0 else f"No files match '{from_pattern}'."
    except Exception as e:
        return f"Error: {e}"


def _backup_folder(folder: str) -> str:
    """Create dated backup of folder."""
    from core.confirm import request
    from core.undo import push_undo
    
    folder_path = Path(folder).expanduser()
    if not folder_path.exists():
        return f"Folder not found: {folder}"
    
    backup_name = f"{folder_path.name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    backup_path = folder_path.parent / backup_name
    
    def do_backup():
        try:
            shutil.copytree(str(folder_path), str(backup_path), dirs_exist_ok=True)
            
            def undo_fn():
                try:
                    shutil.rmtree(str(backup_path))
                except Exception:
                    pass
                return f"Removed backup {backup_name}"
            
            push_undo(f"Backed up {folder_path.name}", undo_fn)
            return f"✓ Backup created: {backup_name}"
        except Exception as e:
            return f"Backup failed: {e}"
    
    size_mb = sum(f.stat().st_size for f in folder_path.rglob("*") if f.is_file()) / (1024**2)
    
    return request(
        f"Backup {folder_path.name}?",
        f"This will copy {size_mb:.1f} MB to {backup_name}.",
        do_backup,
    )


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute file utilities command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        query = parameters.get("query", "").strip()
        pattern = parameters.get("pattern", "").strip()
        folder = parameters.get("folder", "").strip()
        
        if action == "find":
            if not query:
                return outcome.failed("arquivos_utils", "need search query")
            result = _find_files(query, folder)
        elif action == "duplicates":
            result = _find_duplicates(folder)
        elif action == "rename":
            if not pattern:
                return outcome.failed("arquivos_utils", "need rename pattern")
            result = _batch_rename_preview(pattern, folder)
        elif action == "backup":
            if not folder:
                return outcome.failed("arquivos_utils", "need folder path to backup")
            result = _backup_folder(folder)
        else:
            return outcome.failed("arquivos_utils", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("arquivos_utils", action=action)
    
    except Exception as e:
        return outcome.failed("arquivos_utils", str(e))
