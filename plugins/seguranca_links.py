"""
Security & Links: analyze URLs for phishing, check if password was breached (k-anonymity), remove EXIF metadata.
All local/privacy-first. No data uploaded.
"""

import requests
import re
from pathlib import Path
from urllib.parse import urlparse
import hashlib

PLUGIN = {
    "name": "seguranca_links",
    "description": (
        "Security tools: analyze URLs for phishing signs (domain, redirects, SSL), check if password "
        "was breached (k-anonymity, no upload), remove EXIF from images. Say 'check link https://...', "
        "'was my password breached', or 'remove EXIF from photo.jpg'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'check_url', 'check_password', 'remove_exif'."
            },
            "url": {
                "type": "STRING",
                "description": "URL to analyze."
            },
            "password": {
                "type": "STRING",
                "description": "Password to check (for check_password)."
            },
            "image_file": {
                "type": "STRING",
                "description": "Image file to clean EXIF from."
            },
        },
        "required": ["action"],
    },
}


def _check_url(url: str) -> str:
    """Analyze URL for phishing indicators."""
    if not url.startswith("http"):
        url = f"https://{url}"
    
    try:
        parsed = urlparse(url)
        domain = parsed.netloc
        
        result = f"🔍 URL Analysis: {url}\n\n"
        
        # Check domain reputation
        result += f"Domain: {domain}\n"
        
        # Simple heuristics
        if domain.count(".") > 2:
            result += "⚠️ Unusual subdomain depth\n"
        
        # Check for homoglyph attacks (similar characters)
        if "0" in domain and "o" in domain:
            result += "⚠️ Mix of 0 and O (homoglyph risk)\n"
        
        # Try to fetch and check SSL
        try:
            resp = requests.head(url, timeout=5, allow_redirects=False)
            if resp.status_code in (301, 302, 303, 307, 308):
                result += f"🔄 Redirects to: {resp.headers.get('Location', 'unknown')}\n"
            
            result += f"✓ Status: {resp.status_code}\n"
        except requests.exceptions.SSLError:
            result += "🔴 SSL certificate error\n"
        except Exception as e:
            result += f"⚠️ Could not reach: {str(e)[:40]}\n"
        
        result += "\n✓ Check domain manually if unsure"
        return result
    
    except Exception as e:
        return f"Error analyzing URL: {e}"


def _check_password(password: str) -> str:
    """Check if password was breached (using k-anonymity via Have I Been Pwned)."""
    try:
        # Use k-anonymity: only send first 5 chars of SHA1 hash
        sha1 = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
        prefix = sha1[:5]
        suffix = sha1[5:]
        
        # Query HIBP with k-anonymity
        url = f"https://api.pwnedpasswords.com/range/{prefix}"
        resp = requests.get(url, timeout=5, headers={"User-Agent": "JARVIS"})
        resp.raise_for_status()
        
        # Check if our suffix is in the response
        for line in resp.text.split("\r\n"):
            if line.startswith(suffix):
                count = int(line.split(":")[1])
                return f"🔴 Password found {count} times in breach data. CHANGE IT."
        
        return "🟢 Password not found in known breaches (but use unique passwords anyway)"
    
    except requests.exceptions.RequestException as e:
        return f"Could not check (network error): {e}"
    except Exception as e:
        return f"Error checking password: {e}"


def _remove_exif(image_file: str) -> str:
    """Remove EXIF metadata from image."""
    try:
        from PIL import Image
        from PIL.Image import Exif
    except ImportError:
        return "PIL/Pillow not installed. Run: pip install Pillow"
    
    img_path = Path(image_file).expanduser()
    if not img_path.exists():
        return f"Image not found: {image_file}"
    
    if img_path.suffix.lower() not in [".jpg", ".jpeg", ".png", ".gif", ".tiff"]:
        return f"Unsupported format: {img_path.suffix}"
    
    try:
        # Load image
        img = Image.open(img_path)
        
        # Remove EXIF
        data = list(img.getdata())
        image_without_exif = Image.new(img.mode, img.size)
        image_without_exif.putdata(data)
        
        # Save to new file
        output_path = img_path.parent / f"{img_path.stem}_no_exif{img_path.suffix}"
        image_without_exif.save(output_path)
        
        from core.undo import push_undo
        def undo_fn():
            try:
                output_path.unlink()
            except Exception:
                pass
            return f"Removed cleaned image {output_path.name}"
        
        push_undo(f"Removed EXIF from {img_path.name}", undo_fn)
        
        return f"✓ Cleaned image saved: {output_path.name}"
    except Exception as e:
        return f"Error removing EXIF: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute security command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        url = parameters.get("url", "").strip()
        password = parameters.get("password", "").strip()
        image_file = parameters.get("image_file", "").strip()
        
        if action == "check_url":
            if not url:
                return outcome.failed("seguranca_links", "need URL to check")
            result = _check_url(url)
        elif action == "check_password":
            if not password:
                return outcome.failed("seguranca_links", "need password to check")
            result = _check_password(password)
        elif action == "remove_exif":
            if not image_file:
                return outcome.failed("seguranca_links", "need image file")
            result = _remove_exif(image_file)
        else:
            return outcome.failed("seguranca_links", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("seguranca_links", action=action)
    
    except Exception as e:
        return outcome.failed("seguranca_links", str(e))
