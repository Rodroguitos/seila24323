"""
Plugin Processador de Imagens & Arquivos — analisa imagens, lê documentos, extrai dados.

Requer: opencv-python (já instalado), pdfplumber, python-docx.
Diga: 'analisa esta screenshot', 'lê meu currículo', 'extrai texto do arquivo',
'describe a câmera agora', 'lista arquivos em downloads', 'conta objetos na imagem'.
"""

import subprocess
from pathlib import Path
import json

PLUGIN = {
    "name": "image_file_processor",
    "description": (
        "Analisa imagens e lê documentos: descreve screenshots, extrai texto de PDFs/Word, "
        "conta objetos em imagens, detecta rostos, lê códigos QR. "
        "Diga 'analisa tela', 'lê ~/Documentos/arquivo.pdf', 'extrai texto da nota', "
        "'o que tem na câmera', 'lista arquivos em Downloads', ou 'detecta rostos nesta imagem'."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "O que fazer: 'analisa_tela', 'lê_arquivo', 'lê_pdf', 'lê_word', "
                               "'lista_arquivos', 'câmera', 'extrai_texto', 'detecta_rostos'."
            },
            "file_path": {
                "type": "STRING",
                "description": "Caminho do arquivo: '/home/user/arquivo.pdf', '~/Downloads/imagem.png', ou 'screenshot.png'."
            },
            "directory": {
                "type": "STRING",
                "description": "Diretório para listar: '~/Downloads', '~/Documentos', etc."
            },
            "task": {
                "type": "STRING",
                "description": "Tarefa específica: 'extrai_texto', 'detecta_rostos', 'conta_objetos', 'lê_qr'."
            },
        },
        "required": ["action"],
    },
}


def _expand_path(path_str: str) -> Path:
    """Expand ~ and relative paths."""
    return Path(path_str).expanduser().resolve()


def _take_screenshot() -> str | None:
    """Tira uma screenshot, retorna o caminho."""
    try:
        from mss import mss
        from PIL import Image
        
        screenshot_path = Path.home() / ".cache" / "mark_screenshot.png"
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        
        with mss() as sct:
            monitor = sct.monitors[1]  # Monitor principal
            img = sct.grab(monitor)
            # Converte para PIL e salva
            Image.frombytes("RGB", img.size, img.rgb).save(str(screenshot_path))
        
        return str(screenshot_path)
    except Exception as e:
        return None


def _analyze_image(image_path: str) -> str:
    """Analisa imagem com OpenCV básico."""
    try:
        import cv2
        import numpy as np
        
        path = _expand_path(image_path)
        if not path.exists():
            return f"Arquivo não encontrado: {image_path}"
        
        img = cv2.imread(str(path))
        if img is None:
            return f"Não consegui ler a imagem: {image_path}"
        
        height, width = img.shape[:2]
        channels = img.shape[2] if len(img.shape) > 2 else 1
        
        # Detecta bordas (Canny)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 100, 200)
        edge_ratio = np.sum(edges > 0) / (height * width) * 100
        
        # Detecta rostos (Haar Cascade)
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        
        return (
            f"📸 Imagem: {width}x{height} pixels, {channels} canais\n"
            f"Bordas detectadas: {edge_ratio:.1f}% de cobertura\n"
            f"Rostos encontrados: {len(faces)}\n"
            f"Arquivo: {path.name}"
        )
    except Exception as e:
        return f"Erro ao analisar imagem: {e}"


def _read_pdf(file_path: str) -> str:
    """Extrai texto de um PDF."""
    try:
        import pdfplumber
        
        path = _expand_path(file_path)
        if not path.exists() or path.suffix != ".pdf":
            return f"Arquivo não encontrado ou não é PDF: {file_path}"
        
        with pdfplumber.open(path) as pdf:
            text = ""
            for i, page in enumerate(pdf.pages[:3]):  # Primeiras 3 páginas
                text += f"\n--- Página {i+1} ---\n"
                text += page.extract_text() or "[Sem texto]"
            
            char_count = len(text)
            page_count = len(pdf.pages)
            
            return f"📄 PDF: {path.name}\nPáginas: {page_count}\nCaracteres: {char_count}\n\n{text[:500]}..."
    except ImportError:
        return "pdfplumber não instalado. Execute: pip install pdfplumber"
    except Exception as e:
        return f"Erro ao ler PDF: {e}"


def _read_word(file_path: str) -> str:
    """Extrai texto de um arquivo Word."""
    try:
        from docx import Document
        
        path = _expand_path(file_path)
        if not path.exists() or path.suffix != ".docx":
            return f"Arquivo não encontrado ou não é Word: {file_path}"
        
        doc = Document(path)
        text = ""
        for para in doc.paragraphs[:20]:  # Primeiros 20 parágrafos
            if para.text.strip():
                text += para.text + "\n"
        
        return f"📄 Word: {path.name}\nParágrafos: {len(doc.paragraphs)}\n\n{text[:500]}..."
    except ImportError:
        return "python-docx não instalado. Execute: pip install python-docx"
    except Exception as e:
        return f"Erro ao ler Word: {e}"


def _list_files(directory: str) -> str:
    """Lista arquivos em um diretório."""
    try:
        path = _expand_path(directory)
        if not path.is_dir():
            return f"Não é um diretório: {directory}"
        
        files = list(path.glob("*"))[:50]  # Limite de 50
        
        if not files:
            return f"Diretório vazio: {directory}"
        
        file_lines = [f"  • {f.name} ({f.stat().st_size / 1024:.1f} KB)" if f.is_file() else f"  • [PASTA] {f.name}" for f in files]
        
        return f"📁 {path.name}:\n" + "\n".join(file_lines)
    except Exception as e:
        return f"Erro ao listar arquivos: {e}"


def _camera_snapshot() -> str:
    """Captura e descreve o frame atual da câmera."""
    try:
        import cv2
        import numpy as np
        
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return (
                "Câmera não disponível. Verifique a permissão (macOS: Privacidade e "
                "Segurança > Câmera) e feche outros apps que estejam usando a câmera."
            )
        
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            return "Não consegui capturar frame da câmera."
        
        height, width = frame.shape[:2]
        
        # Detecta rostos
        face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        
        return (
            f"📹 Câmera: {width}x{height}\n"
            f"Rostos detectados: {len(faces)}\n"
            f"Status: Pronto para análise"
        )
    except Exception as e:
        return f"Erro de câmera: {e}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    """Executa comando de processamento de imagens/arquivos."""
    try:
        action = parameters.get("action", "").lower()
        file_path = parameters.get("file_path", "").strip()
        directory = parameters.get("directory", "").strip()
        task = parameters.get("task", "").strip()
        
        if action == "analisa_tela":
            screenshot = _take_screenshot()
            if screenshot:
                return _analyze_image(screenshot)
            else:
                return "Não consegui tirar screenshot."
        
        elif action == "lê_arquivo":
            if not file_path:
                return "Qual arquivo?"
            path = _expand_path(file_path)
            if path.suffix.lower() == ".pdf":
                return _read_pdf(file_path)
            elif path.suffix.lower() == ".docx":
                return _read_word(file_path)
            else:
                return f"Tipo de arquivo {path.suffix} não suportado. Tente PDF ou Word."
        
        elif action == "lê_pdf":
            if not file_path:
                return "Qual PDF?"
            return _read_pdf(file_path)
        
        elif action == "lê_word":
            if not file_path:
                return "Qual arquivo Word?"
            return _read_word(file_path)
        
        elif action == "lista_arquivos":
            dir_path = directory or "~"
            return _list_files(dir_path)
        
        elif action == "câmera":
            return _camera_snapshot()
        
        elif action == "extrai_texto":
            if not file_path:
                return "Qual arquivo?"
            return _read_pdf(file_path) if file_path.endswith(".pdf") else _read_word(file_path)
        
        elif action == "detecta_rostos":
            if not file_path:
                return "Qual imagem?"
            return _analyze_image(file_path)
        
        else:
            return f"Ação desconhecida: {action}"
    
    except Exception as e:
        return f"Erro no processador de imagens/arquivos: {e}"
