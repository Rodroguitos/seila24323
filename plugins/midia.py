"""
Media: convert audio/video/image with ffmpeg, compress images, transcribe audio locally.
Requires ffmpeg + faster-whisper (optional, one-click install).
"""

import subprocess
from pathlib import Path

PLUGIN = {
    "name": "midia",
    "description": (
        "Media tools: convert audio/video/image (ffmpeg), compress images in folder, "
        "transcribe audio locally (Whisper). Say 'convert video.mp4 to mp3', "
        "'compress images in Downloads', 'transcribe audio.wav', or 'resize photo.jpg to 800x600'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "What to do: 'convert', 'compress', 'transcribe', 'resize'."
            },
            "input": {
                "type": "STRING",
                "description": "Input file path."
            },
            "output": {
                "type": "STRING",
                "description": "Output file or format."
            },
            "size": {
                "type": "STRING",
                "description": "Size for compress/resize: '800x600' or '50%'."
            },
        },
        "required": ["action"],
    },
}


def _convert_media(input_file: str, output_file: str = None) -> str:
    """Convert media file using ffmpeg."""
    input_path = Path(input_file).expanduser()
    
    if not input_path.exists():
        return f"File not found: {input_file}"
    
    # Auto-detect output format from extension if not provided
    if not output_file:
        # Default conversions
        ext_map = {
            ".mp4": ".mp3",
            ".mkv": ".mp4",
            ".wav": ".mp3",
            ".m4a": ".mp3",
        }
        new_ext = ext_map.get(input_path.suffix.lower(), ".mp4")
        output_file = input_path.stem + new_ext
    
    output_path = Path(output_file).expanduser()
    
    try:
        # Try ffmpeg
        result = subprocess.run(
            ["ffmpeg", "-i", str(input_path), "-y", str(output_path)],
            capture_output=True,
            timeout=60,
        )
        
        if result.returncode == 0 and output_path.exists():
            size_mb = output_path.stat().st_size / (1024**2)
            return f"✓ Converted to {output_path.name} ({size_mb:.1f} MB)"
        else:
            return "ffmpeg conversion failed or ffmpeg not installed. Run: sudo apt install ffmpeg"
    except subprocess.TimeoutExpired:
        return "Conversion timed out (> 60s)"
    except Exception as e:
        return f"Error: {e}"


def _compress_images(folder: str = None, quality: int = 75) -> str:
    """Compress images in folder."""
    try:
        from PIL import Image
    except ImportError:
        return "PIL not installed. Run: pip install Pillow"
    
    if not folder:
        folder = str(Path.home() / "Downloads")
    
    folder_path = Path(folder).expanduser()
    if not folder_path.exists():
        return f"Folder not found: {folder}"
    
    compressed = 0
    total_saved_mb = 0
    
    try:
        for img_file in folder_path.glob("*.{jpg,jpeg,png,gif}"):
            try:
                img = Image.open(img_file)
                original_size = img_file.stat().st_size / (1024**2)
                
                # Compress
                img.save(img_file, quality=quality, optimize=True)
                
                new_size = img_file.stat().st_size / (1024**2)
                total_saved_mb += original_size - new_size
                compressed += 1
                
                if compressed >= 20:
                    break
            except Exception:
                pass
        
        return f"✓ Compressed {compressed} images, saved {total_saved_mb:.1f} MB"
    except Exception as e:
        return f"Error compressing: {e}"


def _transcribe_audio(audio_file: str) -> str:
    """Transcribe audio locally using Whisper."""
    try:
        import faster_whisper
    except ImportError:
        return "faster-whisper not installed. Run: pip install faster-whisper"
    
    audio_path = Path(audio_file).expanduser()
    if not audio_path.exists():
        return f"File not found: {audio_file}"
    
    try:
        model = faster_whisper.WhisperModel("base", device="cpu")
        segments, info = model.transcribe(str(audio_path))
        
        text = ""
        for segment in segments:
            text += segment.text + " "
        
        result = f"📝 Transcription:\n{text.strip()}"
        
        # Save to file
        output_file = audio_path.stem + ".txt"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(text.strip())
        
        result += f"\n✓ Saved to {output_file}"
        return result
    except Exception as e:
        return f"Transcription error: {e}"


def _resize_image(image_file: str, size: str) -> str:
    """Resize image to given size."""
    try:
        from PIL import Image
    except ImportError:
        return "PIL not installed. Run: pip install Pillow"
    
    img_path = Path(image_file).expanduser()
    if not img_path.exists():
        return f"File not found: {image_file}"
    
    try:
        img = Image.open(img_path)
        
        # Parse size: "800x600" or "50%"
        if "%" in size:
            percent = int(size.rstrip("%")) / 100
            new_size = (int(img.width * percent), int(img.height * percent))
        else:
            parts = size.split("x")
            new_size = (int(parts[0]), int(parts[1]))
        
        img_resized = img.resize(new_size, Image.Resampling.LANCZOS)
        
        output_file = img_path.stem + "_resized" + img_path.suffix
        img_resized.save(output_file)
        
        return f"✓ Resized to {new_size}: {output_file}"
    except Exception as e:
        return f"Error resizing: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Execute media command."""
    from core import outcome
    
    try:
        action = parameters.get("action", "").lower()
        input_file = parameters.get("input", "").strip()
        output_file = parameters.get("output", "").strip()
        size = parameters.get("size", "").strip()
        
        if action == "convert":
            if not input_file:
                return outcome.failed("midia", "need input file")
            result = _convert_media(input_file, output_file)
        elif action == "compress":
            result = _compress_images(input_file)
        elif action == "transcribe":
            if not input_file:
                return outcome.failed("midia", "need audio file")
            result = _transcribe_audio(input_file)
        elif action == "resize":
            if not input_file or not size:
                return outcome.failed("midia", "need input file and size")
            result = _resize_image(input_file, size)
        else:
            return outcome.failed("midia", f"unknown action: {action}")
        
        if player:
            try:
                player.write_log(f"JARVIS: {result}")
            except Exception:
                pass
        
        return outcome.done("midia", action=action)
    
    except Exception as e:
        return outcome.failed("midia", str(e))
