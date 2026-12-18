"""
Fun & Games plugin — dice rolls, coin flips, random decisions, and more.

Just for entertainment!
"""

import random
import requests

PLUGIN = {
    "name": "fun_games",
    "description": (
        "Have fun with random decisions. Say 'roll a die', 'flip a coin', 'pick a number between 1 and 100', "
        "'should I go out today', 'tell me a joke', 'pick a random movie', or 'random quote'. "
        "No setup needed — just play!"
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'roll_die', 'flip_coin', 'random_number', 'yes_no', 'joke', 'movie', 'quote'."
            },
            "sides": {
                "type": "STRING",
                "description": "Number of sides for dice (default 6). For 'random_number', 'min' and 'max' instead."
            },
            "min": {
                "type": "STRING",
                "description": "Minimum for random number."
            },
            "max": {
                "type": "STRING",
                "description": "Maximum for random number."
            },
        },
        "required": ["action"],
    },
}


def _roll_die(sides: int = 6) -> str:
    """Roll a die."""
    sides = max(2, min(1000, sides))  # Clamp to reasonable range
    result = random.randint(1, sides)
    return f"🎲 You rolled a {result} (1–{sides})!"


def _flip_coin() -> str:
    """Flip a coin."""
    result = random.choice(["heads", "tails"])
    return f"🪙 It's {result}!"


def _random_number(min_val: int = 1, max_val: int = 100) -> str:
    """Pick a random number."""
    min_val = max(0, min(1_000_000, min_val))
    max_val = max(0, min(1_000_000, max_val))
    if min_val > max_val:
        min_val, max_val = max_val, min_val
    result = random.randint(min_val, max_val)
    return f"🎯 Your random number is {result} (between {min_val} and {max_val})."


def _yes_no() -> str:
    """Yes or no decision."""
    choices = [
        "Yes, definitely!",
        "No, don't do it.",
        "Maybe, it depends.",
        "Yes, go for it!",
        "No, bad idea.",
        "Ask again later.",
        "It's a sign to try.",
        "Better not.",
    ]
    return random.choice(choices)


def _joke() -> str:
    """Fetch a random joke."""
    try:
        resp = requests.get("https://official-joke-api.appspot.com/random_joke", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        return f"😄 {data.get('setup')} ... {data.get('punchline')}"
    except Exception:
        # Fallback jokes
        jokes = [
            "Why don't scientists trust atoms? Because they make up everything!",
            "What do you call a fish wearing a crown? A king fish!",
            "Why did the scarecrow win an award? He was outstanding in his field!",
            "What's the best thing about Switzerland? I don't know, but their flag is a big plus.",
        ]
        return f"😄 {random.choice(jokes)}"


def _random_movie() -> str:
    """Suggest a random movie genre or title."""
    genres = [
        "Action", "Comedy", "Drama", "Horror", "Sci-Fi", "Fantasy",
        "Romance", "Thriller", "Animation", "Documentary",
    ]
    movies = [
        "The Shawshank Redemption", "Inception", "Pulp Fiction",
        "The Dark Knight", "Forrest Gump", "Interstellar",
        "Fight Club", "Parasite", "Everything Everywhere All at Once",
    ]
    return f"🎬 How about a {random.choice(genres)} movie? Or try: {random.choice(movies)}"


def _quote() -> str:
    """Fetch a random inspiring quote."""
    try:
        resp = requests.get("https://api.quotable.io/random", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        return f"💭 \"{data.get('content')}\" — {data.get('author', 'Unknown')}"
    except Exception:
        # Fallback quotes
        quotes = [
            "The only way to do great work is to love what you do. — Steve Jobs",
            "Innovation distinguishes between a leader and a follower. — Steve Jobs",
            "Life is 10% what happens to you and 90% how you react to it. — Charles R. Swindoll",
            "The best time to plant a tree was 20 years ago. The second best time is now. — Chinese Proverb",
        ]
        return f"💭 {random.choice(quotes)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute fun & games command."""
    try:
        action = parameters.get("action", "").lower().replace(" ", "_")
        
        if action == "roll_die" or action == "roll":
            sides = 6
            if parameters.get("sides"):
                try:
                    sides = int(parameters.get("sides"))
                except ValueError:
                    pass
            return _roll_die(sides)
        
        elif action == "flip_coin" or action == "flip":
            return _flip_coin()
        
        elif action == "random_number":
            min_val = 1
            max_val = 100
            if parameters.get("min"):
                try:
                    min_val = int(parameters.get("min"))
                except ValueError:
                    pass
            if parameters.get("max"):
                try:
                    max_val = int(parameters.get("max"))
                except ValueError:
                    pass
            return _random_number(min_val, max_val)
        
        elif action in ("yes_no", "should_i", "decision"):
            return _yes_no()
        
        elif action == "joke":
            return _joke()
        
        elif action in ("movie", "random_movie"):
            return _random_movie()
        
        elif action == "quote":
            return _quote()
        
        else:
            return f"Unknown action: {action}. Try 'roll die', 'flip coin', 'random number', 'joke', 'movie', 'quote', or 'yes or no'."
    
    except Exception as e:
        return f"Fun & games error: {e}"
