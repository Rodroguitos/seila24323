"""
Network tools: public IP, port listeners, speedtest, site status (response time + SSL validity).
No heavy deps, uses public APIs and system tools. No auth needed.
"""

import subprocess
import socket
import ssl
import requests
from pathlib import Path
from datetime import datetime, timedelta

PLUGIN = {
    "name": "rede",
    "description": (
        "Check network: show public IP, list ports in use, run speedtest, check if a site is up "
        "(response time + SSL validity). Say 'my IP', 'what ports are open', 'speedtest', "
        "'is example.com up', or 'SSL certificate for github.com'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to check: 'ip', 'ports', 'speedtest', 'site_status', 'ssl'."
            },
            "site": {
                "type": "STRING",
                "description": "Domain to check (for 'site_status' and 'ssl' actions)."
            },
            "port": {
                "type": "STRING",
                "description": "Port number to check (for 'ports' action)."
            },
        },
        "required": ["action"],
    },
}


def _get_public_ip() -> str:
    """Get public IP address."""
    try:
        resp = requests.get("https://api.ipify.org?format=json", timeout=5)
        resp.raise_for_status()
        ip = resp.json().get("ip", "unknown")
        return f"🌐 Your public IP: {ip}"
    except Exception as e:
        return f"Could not fetch IP: {e}"


def _get_listening_ports() -> str:
    """List ports in use (Linux/macOS)."""
    try:
        # Try netstat or ss
        for cmd in [["ss", "-tuln"], ["netstat", "-tuln"]]:
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=5,
                    text=True,
                )
                if result.returncode == 0:
                    lines = result.stdout.split("\n")
                    # Parse listening ports
                    ports = set()
                    for line in lines:
                        if "LISTEN" in line:
                            parts = line.split()
                            for part in parts:
                                if ":" in part:
                                    port_str = part.split(":")[-1]
                                    try:
                                        ports.add(int(port_str))
                                    except ValueError:
                                        pass
                    if ports:
                        sorted_ports = sorted(ports)
                        return f"🔌 Listening ports: {', '.join(map(str, sorted_ports[:20]))}"
                    break
            except Exception:
                continue
        
        return "Could not list ports (ss/netstat not available)."
    except Exception as e:
        return f"Error listing ports: {e}"


def _speedtest() -> str:
    """Run a simple speedtest using fast.com or similar."""
    try:
        # Use speedtest-cli if available
        result = subprocess.run(
            ["speedtest-cli", "--simple"],
            capture_output=True,
            timeout=60,
            text=True,
        )
        if result.returncode == 0:
            lines = result.stdout.strip().split("\n")
            if len(lines) >= 2:
                download, upload = lines[0], lines[1]
                return f"⚡ Speedtest:\n  Download: {download} Mbps\n  Upload: {upload} Mbps"
        
        return "speedtest-cli not installed. Run: pip install speedtest-cli"
    except subprocess.TimeoutExpired:
        return "Speedtest timed out (took > 60s)."
    except Exception as e:
        return f"Speedtest error: {e}"


def _check_site_status(site: str) -> str:
    """Check if a site is up and response time."""
    if not site:
        return "Which site?"
    
    if not site.startswith("http"):
        site = f"https://{site}"
    
    try:
        start = datetime.now()
        resp = requests.get(site, timeout=10, allow_redirects=True)
        elapsed = (datetime.now() - start).total_seconds()
        
        status = "🟢 UP" if resp.status_code < 400 else "🟡 SLOW/ERROR"
        return f"{status} — {resp.status_code} in {elapsed:.2f}s"
    except requests.exceptions.Timeout:
        return "🔴 DOWN — timeout (> 10s)"
    except requests.exceptions.ConnectionError:
        return "🔴 DOWN — no connection"
    except Exception as e:
        return f"Error: {e}"


def _check_ssl(site: str) -> str:
    """Check SSL certificate validity."""
    if not site:
        return "Which site?"
    
    site = site.replace("https://", "").replace("http://", "").split("/")[0]
    
    try:
        context = ssl.create_default_context()
        with socket.create_connection((site, 443), timeout=5) as sock:
            with context.wrap_socket(sock, server_hostname=site) as ssock:
                cert = ssock.getpeercert()
                
                # Get expiration date
                not_after = cert.get("notAfter")
                if not_after:
                    # Parse SSL date format
                    exp_date = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
                    days_left = (exp_date - datetime.now()).days
                    
                    if days_left < 0:
                        return f"🔴 Certificate EXPIRED {-days_left} days ago"
                    elif days_left < 30:
                        return f"⚠️ Certificate expires in {days_left} days"
                    else:
                        return f"🟢 Certificate valid for {days_left} more days"
                
                return "🟢 Certificate is valid"
    except socket.gaierror:
        return "🔴 Could not resolve domain"
    except ssl.SSLError as e:
        return f"🔴 SSL error: {str(e)[:60]}"
    except Exception as e:
        return f"Error checking SSL: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute network command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        site = parameters.get("site", "").strip()
        
        if action == "ip":
            result = _get_public_ip()
        elif action == "ports":
            result = _get_listening_ports()
        elif action == "speedtest":
            result = _speedtest()
        elif action == "site_status":
            if not site:
                return outcome.failed("rede", "site parameter required for site_status")
            result = _check_site_status(site)
        elif action == "ssl":
            if not site:
                return outcome.failed("rede", "site parameter required for ssl")
            result = _check_ssl(site)
        else:
            return outcome.failed("rede", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("rede", action=action, result=result)
    
    except Exception as e:
        return outcome.failed("rede", str(e))
