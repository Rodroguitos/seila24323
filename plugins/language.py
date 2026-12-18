"""
Language learning: vocabulary drills, translation, pronunciation, grammar tips.
"""

import json
from pathlib import Path
from datetime import datetime

PLUGIN = {
    "name": "language",
    "description": (
        "Language learning: vocabulary practice, translation, pronunciation guide, grammar explanations. "
        "Say 'translate hello to Spanish', 'vocabulary drill French', 'pronunciation guide', or 'grammar tip'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "translate, vocabulary, pronunciation, grammar, flashcards, progress.",
            },
            "text": {
                "type": "STRING",
                "description": "Text to translate or word to learn.",
            },
            "language": {
                "type": "STRING",
                "description": "Spanish, French, German, Portuguese, Japanese, Mandarin, etc.",
            },
            "source_language": {
                "type": "STRING",
                "description": "Source language (defaults to English).",
            },
        },
        "required": ["action"],
    },
}

LANGUAGE_PROGRESS_FILE = Path.home() / ".jarvis" / "language_progress.json"


def _load_progress() -> dict:
    """Load language learning progress."""
    try:
        if LANGUAGE_PROGRESS_FILE.exists():
            with open(LANGUAGE_PROGRESS_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    
    return {
        "vocabularies": {},
        "lessons_completed": 0,
        "current_language": "Spanish",
        "streak_days": 0,
    }


def _save_progress(data: dict) -> None:
    """Save learning progress."""
    try:
        LANGUAGE_PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LANGUAGE_PROGRESS_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass


def _translate(text: str, language: str, source_lang: str = "English") -> str:
    """Translate text to target language."""
    try:
        from core import gemini
        
        prompt = f"Translate this {source_lang} text to {language}: '{text}'\n\nRespond with ONLY the translation, nothing else."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"🌍 {language}: {result}"
        else:
            return "Translation failed"
    
    except Exception as e:
        return f"Translation error: {str(e)}"


def _vocabulary_drill(language: str, count: int = 5) -> str:
    """Generate vocabulary drill for language."""
    try:
        from core import gemini
        
        prompt = f"Generate {count} common {language} vocabulary words with English translations. Format: Word (pronunciation) - English meaning. Give exactly {count} words."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"📚 {language} Vocabulary Drill:\n{result}"
        else:
            return "Could not generate vocabulary"
    
    except Exception as e:
        return f"Vocabulary error: {str(e)}"


def _pronunciation_guide(word: str, language: str) -> str:
    """Get pronunciation guide for a word."""
    try:
        from core import gemini
        
        prompt = f"How do you pronounce the {language} word '{word}'? Provide phonetic spelling (like how to say it in English sounds). Be concise."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"🔊 Pronunciation:\n{result}"
        else:
            return "Could not get pronunciation"
    
    except Exception as e:
        return f"Pronunciation error: {str(e)}"


def _grammar_tip(language: str, topic: str = None) -> str:
    """Get grammar explanation for a language."""
    try:
        from core import gemini
        
        if topic:
            prompt = f"Explain {language} grammar rule for {topic}. Give one clear explanation with an example sentence."
        else:
            prompt = f"Give one common {language} grammar tip that learners struggle with. Include an example."
        
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            return f"📖 {language} Grammar:\n{result}"
        else:
            return "Could not get grammar tip"
    
    except Exception as e:
        return f"Grammar error: {str(e)}"


def _flashcard_practice(language: str) -> str:
    """Start flashcard practice session."""
    try:
        progress = _load_progress()
        
        # Generate simple flashcard set
        from core import gemini
        
        prompt = f"Create 3 {language} learning flashcards. Format:\nQ: English phrase\nA: {language} translation\n\nMake it conversational."
        result = gemini.text(prompt, tier=gemini.FAST)
        
        if result:
            progress["lessons_completed"] += 1
            progress["current_language"] = language
            _save_progress(progress)
            
            return f"🎯 {language} Flashcards:\n{result}\n\n✓ Lesson tracked"
        else:
            return "Could not generate flashcards"
    
    except Exception as e:
        return f"Flashcard error: {str(e)}"


def _get_progress() -> str:
    """Get learning progress statistics."""
    try:
        progress = _load_progress()
        
        result = "📊 Language Learning Progress:\n"
        result += f"  Current Language: {progress['current_language']}\n"
        result += f"  Lessons Completed: {progress['lessons_completed']}\n"
        result += f"  Learning Streak: {progress['streak_days']} days\n"
        result += f"  Vocabulary Words: {sum(len(v) for v in progress.get('vocabularies', {}).values())}"
        
        return result
    
    except Exception as e:
        return f"Progress error: {str(e)}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute language learning command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        text = parameters.get("text", "").strip()
        language = parameters.get("language", "Spanish").strip()
        source_lang = parameters.get("source_language", "English").strip()
        
        if not action:
            return outcome.failed("language", "need action")
        
        if action == "translate":
            if not text:
                return outcome.failed("language", "need text to translate")
            result = _translate(text, language, source_lang)
        elif action == "vocabulary":
            result = _vocabulary_drill(language)
        elif action == "pronunciation":
            if not text:
                return outcome.failed("language", "need word for pronunciation")
            result = _pronunciation_guide(text, language)
        elif action == "grammar":
            result = _grammar_tip(language)
        elif action == "flashcards":
            result = _flashcard_practice(language)
        elif action == "progress":
            result = _get_progress()
        else:
            return outcome.failed("language", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(result)
            except Exception:
                pass
        
        return outcome.done("language", action=action, language=language)
    
    except Exception as e:
        return outcome.failed("language", str(e))
