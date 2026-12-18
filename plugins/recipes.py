"""
Recipe finder: search recipes, nutrition info, meal planning, shopping list generator.
"""

import json
from pathlib import Path
from datetime import datetime

PLUGIN = {
    "name": "recipes",
    "description": (
        "Recipe finder: search by ingredient, cuisine, diet type, nutrition info, meal planning, shopping list. "
        "Say 'find recipe with chicken', 'Italian recipes', 'vegan breakfast', 'nutrition info', or 'generate shopping list'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "search, cuisine, diet, nutrition, meal_plan, shopping_list, favorites.",
            },
            "query": {
                "type": "STRING",
                "description": "Ingredient, dish name, or search term.",
            },
            "cuisine": {
                "type": "STRING",
                "description": "Italian, Asian, Mexican, Mediterranean, Indian, etc.",
            },
            "diet": {
                "type": "STRING",
                "description": "vegan, vegetarian, gluten-free, keto, paleo, low-carb.",
            },
        },
        "required": ["action"],
    },
}

RECIPES_FILE = Path.home() / ".jarvis" / "recipes_data.json"


def _load_recipes_data() -> dict:
    """Load recipes and favorites."""
    try:
        if RECIPES_FILE.exists():
            with open(RECIPES_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    
    return {
        "favorites": [],
        "meal_plan": [],
        "shopping_list": [],
    }


def _save_recipes_data(data: dict) -> None:
    """Save recipes data."""
    try:
        RECIPES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(RECIPES_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def _search_recipe(query: str) -> str:
    """Search for recipes by ingredient or name."""
    try:
        from core import gemini
        
        prompt = f"Find 3 popular recipes with {query}. For each, provide: name, ingredients list, and brief cooking instructions. Keep it concise."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"🍽️ Recipes with {query}:\n{result}"
        else:
            return "No recipes found"
    
    except Exception as e:
        return f"Search error: {str(e)}"


def _search_by_cuisine(cuisine: str) -> str:
    """Search recipes by cuisine type."""
    try:
        from core import gemini
        
        prompt = f"Suggest 2 authentic {cuisine} recipes that are easy to make at home. Include main ingredients and prep time."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"🍴 {cuisine} Recipes:\n{result}"
        else:
            return "Could not find recipes"
    
    except Exception as e:
        return f"Cuisine search error: {str(e)}"


def _search_by_diet(diet_type: str) -> str:
    """Search recipes by diet type."""
    try:
        from core import gemini
        
        prompt = f"Suggest 2 delicious {diet_type} recipes. Include ingredients and cooking instructions. Keep it brief."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"🌱 {diet_type.title()} Recipes:\n{result}"
        else:
            return "Could not find recipes"
    
    except Exception as e:
        return f"Diet search error: {str(e)}"


def _get_nutrition_info(recipe_name: str) -> str:
    """Get nutrition information for a recipe."""
    try:
        from core import gemini
        
        prompt = f"Provide nutrition facts for a typical serving of {recipe_name}. Include: calories, protein, carbs, fat, fiber. Be concise."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"📊 Nutrition - {recipe_name}:\n{result}"
        else:
            return "Could not get nutrition info"
    
    except Exception as e:
        return f"Nutrition error: {str(e)}"


def _generate_meal_plan(days: int = 7, diet_type: str = None) -> str:
    """Generate a meal plan."""
    try:
        from core import gemini
        
        diet_str = f"{diet_type}" if diet_type else "balanced"
        prompt = f"Create a {days}-day {diet_str} meal plan. For each day, suggest breakfast, lunch, and dinner (keep it simple). Format clearly."
        result = gemini.text(prompt, tier=gemini.SMART)
        
        if result:
            return f"📋 {days}-Day Meal Plan:\n{result}"
        else:
            return "Could not generate meal plan"
    
    except Exception as e:
        return f"Meal plan error: {str(e)}"


def _generate_shopping_list(meal_plan_input: str = None) -> str:
    """Generate a shopping list from meal plan."""
    try:
        from core import gemini
        
        if meal_plan_input:
            prompt = f"Based on this meal plan, generate a organized shopping list by category (Produce, Proteins, Dairy, etc.):\n{meal_plan_input}"
        else:
            prompt = "Generate a shopping list for a week of healthy eating. Organize by store section."
        
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            recipes_data = _load_recipes_data()
            recipes_data["shopping_list"] = result
            _save_recipes_data(recipes_data)
            
            return f"🛒 Shopping List:\n{result}"
        else:
            return "Could not generate shopping list"
    
    except Exception as e:
        return f"Shopping list error: {str(e)}"


def _get_favorites() -> str:
    """Get favorite recipes."""
    try:
        recipes_data = _load_recipes_data()
        
        if not recipes_data.get("favorites"):
            return "No favorite recipes saved yet. Use 'save favorite' action to add one."
        
        result = "❤️ Favorite Recipes:\n"
        for idx, recipe in enumerate(recipes_data["favorites"], 1):
            result += f"  {idx}. {recipe}\n"
        
        return result
    
    except Exception as e:
        return f"Favorites error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute recipe command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        query = parameters.get("query", "").strip()
        cuisine = parameters.get("cuisine", "").strip()
        diet = parameters.get("diet", "").strip()
        
        if not action:
            return outcome.failed("recipes", "need action")
        
        if action == "search":
            if not query:
                return outcome.failed("recipes", "need ingredient or dish name")
            result = _search_recipe(query)
        elif action == "cuisine":
            if not cuisine:
                return outcome.failed("recipes", "need cuisine type")
            result = _search_by_cuisine(cuisine)
        elif action == "diet":
            if not diet:
                return outcome.failed("recipes", "need diet type")
            result = _search_by_diet(diet)
        elif action == "nutrition":
            if not query:
                return outcome.failed("recipes", "need recipe name")
            result = _get_nutrition_info(query)
        elif action == "meal_plan":
            result = _generate_meal_plan(7, diet)
        elif action == "shopping_list":
            result = _generate_shopping_list()
        elif action == "favorites":
            result = _get_favorites()
        else:
            return outcome.failed("recipes", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(result)
            except Exception:
                pass
        
        return outcome.done("recipes", action=action)
    
    except Exception as e:
        return outcome.failed("recipes", str(e))
