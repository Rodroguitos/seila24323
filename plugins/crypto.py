"""
Crypto tracker: price alerts, portfolio tracking, exchange rates, market news.
"""

import json
from pathlib import Path
from datetime import datetime

PLUGIN = {
    "name": "crypto",
    "description": (
        "Crypto tracker: Bitcoin/Ethereum prices, portfolio value, price alerts, market trends. "
        "Say 'Bitcoin price', 'Ethereum trending', 'set alert at $50k', 'portfolio value' or 'top gainers'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "price, portfolio, alert, trends, exchange_rate, top_gainers, top_losers.",
            },
            "coin": {
                "type": "STRING",
                "description": "Bitcoin, Ethereum, Cardano, Solana, etc (defaults to Bitcoin).",
            },
            "threshold": {
                "type": "STRING",
                "description": "Price threshold for alerts (e.g. '50000' for $50k).",
            },
            "currency": {
                "type": "STRING",
                "description": "USD, EUR, BRL, etc (defaults to USD).",
            },
        },
        "required": ["action"],
    },
}

PORTFOLIO_FILE = Path.home() / ".jarvis" / "crypto_portfolio.json"


def _load_portfolio() -> dict:
    """Load cryptocurrency portfolio."""
    try:
        if PORTFOLIO_FILE.exists():
            with open(PORTFOLIO_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {"holdings": {}, "alerts": []}


def _save_portfolio(data: dict) -> None:
    """Save cryptocurrency portfolio."""
    try:
        PORTFOLIO_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(PORTFOLIO_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def _get_crypto_price(coin: str, currency: str = "USD") -> str:
    """Fetch cryptocurrency price from API."""
    try:
        from core import gemini
        
        prompt = f"What is the current price of {coin} in {currency}? Give only the price and percentage change in 24h. Be concise."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"💰 {coin}: {result}"
        else:
            return f"Could not fetch {coin} price"
    
    except Exception as e:
        return f"Price fetch error: {str(e)}"


def _set_price_alert(coin: str, threshold: str) -> str:
    """Set a price alert for a cryptocurrency."""
    try:
        portfolio = _load_portfolio()
        
        threshold_val = float(threshold)
        alert = {
            "coin": coin,
            "threshold": threshold_val,
            "created_at": datetime.now().isoformat(),
            "triggered": False
        }
        
        portfolio["alerts"].append(alert)
        _save_portfolio(portfolio)
        
        return f"🚨 Alert set: {coin} at ${threshold_val:,.2f}"
    
    except ValueError:
        return "Invalid threshold value"
    except Exception as e:
        return f"Alert error: {str(e)}"


def _get_portfolio_value() -> str:
    """Calculate portfolio total value."""
    try:
        portfolio = _load_portfolio()
        
        if not portfolio.get("holdings"):
            return "Portfolio is empty. Add holdings to track them."
        
        total = 0
        result = "💼 Crypto Portfolio:\n"
        
        for coin, amount in portfolio["holdings"].items():
            # In a real implementation, fetch current price
            result += f"  {coin}: {amount} (value TBD)\n"
            total += amount
        
        result += f"\nTotal value: ${total:,.2f} (estimated)"
        return result
    
    except Exception as e:
        return f"Portfolio error: {str(e)}"


def _get_market_trends(market_type: str = "top_gainers") -> str:
    """Get trending cryptocurrencies."""
    try:
        from core import gemini
        
        if market_type == "top_gainers":
            prompt = "What are the top 5 crypto gainers in the last 24h? List coin name and % gain."
        elif market_type == "top_losers":
            prompt = "What are the top 5 crypto losers in the last 24h? List coin name and % loss."
        else:
            prompt = "What are the most popular cryptocurrencies trending today?"
        
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"📊 {market_type.replace('_', ' ').title()}:\n{result}"
        else:
            return "Could not fetch market data"
    
    except Exception as e:
        return f"Market data error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute crypto command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        coin = parameters.get("coin", "Bitcoin").strip()
        threshold = parameters.get("threshold", "").strip()
        currency = parameters.get("currency", "USD").strip()
        
        if not action:
            return outcome.failed("crypto", "need action")
        
        if action == "price":
            result = _get_crypto_price(coin, currency)
        elif action == "portfolio":
            result = _get_portfolio_value()
        elif action == "alert":
            if not threshold:
                return outcome.failed("crypto", "need threshold for alert")
            result = _set_price_alert(coin, threshold)
        elif action == "trends":
            result = _get_market_trends("trends")
        elif action == "top_gainers":
            result = _get_market_trends("top_gainers")
        elif action == "top_losers":
            result = _get_market_trends("top_losers")
        elif action == "exchange_rate":
            result = _get_crypto_price(coin, currency)
        else:
            return outcome.failed("crypto", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(result)
            except Exception:
                pass
        
        return outcome.done("crypto", action=action, coin=coin)
    
    except Exception as e:
        return outcome.failed("crypto", str(e))
