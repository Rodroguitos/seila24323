"""Background capture and MJPEG streaming for the Holo monitor."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from enum import Enum
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np


class BGType(Enum):
    WEBCAM = "webcam"
    SCREEN = "screen"
    IMAGE = "image"
    COLOR = "color"
    BLUR = "blur"


@dataclass
class FrameBuffer:
    """Thread-safe storage for the latest encoded frame."""

    frame: bytes | None = None
    timestamp: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def set_frame(self, frame_bytes: bytes):
        with self.lock:
            self.frame = frame_bytes
            self.timestamp = time.time()

    def get_frame(self) -> tuple[bytes | None, float]:
        with self.lock:
            return self.frame, self.timestamp


class MJPEGStreamer:
    """Serve the most recent JPEG frame at `/stream`."""

    def __init__(self, port: int = 8000, buffer_size: int = 2, host: str = "0.0.0.0"):
        self.port = int(port)
        self.host = host
        self.buffer = FrameBuffer()
        self.running = False
        self.thread: threading.Thread | None = None
        self.server: ThreadingHTTPServer | None = None
        self._server_lock = threading.Lock()

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run_server, daemon=True, name="holo-mjpeg")
        self.thread.start()

    def stop(self):
        self.running = False
        with self._server_lock:
            server = self.server
        if server is not None:
            server.shutdown()
            server.server_close()
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(timeout=2)
        self.thread = None
        with self._server_lock:
            self.server = None

    def push_frame(self, frame: bytes):
        self.buffer.set_frame(frame)

    def _run_server(self):
        streamer = self

        class MJPEGHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/stream":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Cache-Control", "no-cache, private")
                self.send_header("Pragma", "no-cache")
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.end_headers()
                last_timestamp = -1.0
                try:
                    while streamer.running:
                        frame, timestamp = streamer.buffer.get_frame()
                        if frame is not None and timestamp != last_timestamp:
                            self.wfile.write(b"--frame\r\n")
                            self.wfile.write(b"Content-Type: image/jpeg\r\n")
                            self.wfile.write(f"Content-Length: {len(frame)}\r\n\r\n".encode("ascii"))
                            self.wfile.write(frame)
                            self.wfile.write(b"\r\n")
                            last_timestamp = timestamp
                        time.sleep(0.03)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass

            def log_message(self, format, *args):
                return

        try:
            server = ThreadingHTTPServer((self.host, self.port), MJPEGHandler)
            server.daemon_threads = True
            with self._server_lock:
                self.server = server
            print(f"[MJPEG] Stream: http://localhost:{self.port}/stream")
            server.serve_forever(poll_interval=0.2)
        except OSError as exc:
            self.running = False
            print(f"[MJPEG] Could not start server on port {self.port}: {exc}")
        finally:
            with self._server_lock:
                server = self.server
                self.server = None
            if server is not None:
                server.server_close()


class BackgroundRenderer:
    """Capture and encode webcam, image, or solid-color backgrounds."""

    def __init__(self, bg_type: BGType = BGType.WEBCAM, source: str = "0"):
        self.bg_type = bg_type
        self.source = source
        self.capture = None
        self.image = None
        self.color = (10, 10, 10)
        self.blur_strength = 15

    def initialize(self) -> bool:
        self.release()
        if self.bg_type in (BGType.WEBCAM, BGType.BLUR):
            try:
                camera_id = int(self.source)
            except (TypeError, ValueError):
                camera_id = 0
            self.capture = cv2.VideoCapture(camera_id)
            if not self.capture.isOpened():
                self.capture.release()
                self.capture = None
                print(f"[BG] Failed to open camera {camera_id}")
                return False
            self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.capture.set(cv2.CAP_PROP_FPS, 30)
            return True

        if self.bg_type == BGType.IMAGE:
            image_path = Path(self.source).expanduser()
            if not image_path.is_file():
                print(f"[BG] Image not found: {image_path}")
                return False
            self.image = cv2.imread(str(image_path))
            if self.image is None:
                print(f"[BG] Failed to load image: {image_path}")
                return False
        return True

    def release(self):
        if self.capture is not None:
            self.capture.release()
            self.capture = None
        self.image = None

    def get_frame(self, W: int, H: int) -> bytes | None:
        W, H = int(W), int(H)
        if W <= 0 or H <= 0:
            return None

        frame = None
        if self.bg_type in (BGType.WEBCAM, BGType.BLUR):
            if self.capture is None or not self.capture.isOpened():
                return None
            ok, frame = self.capture.read()
            if not ok or frame is None:
                return None
            frame = cv2.resize(frame, (W, H), interpolation=cv2.INTER_AREA)
            if self.bg_type == BGType.BLUR:
                kernel = max(3, int(self.blur_strength) | 1)
                frame = cv2.GaussianBlur(frame, (kernel, kernel), 0)
        elif self.bg_type == BGType.IMAGE:
            if self.image is None:
                return None
            frame = cv2.resize(self.image, (W, H), interpolation=cv2.INTER_AREA)
        elif self.bg_type == BGType.COLOR:
            frame = np.zeros((H, W, 3), dtype=np.uint8)
            frame[:] = tuple(reversed(self.color))
        else:
            return None

        ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return encoded.tobytes() if ok else None

    def set_color(self, rgb: tuple):
        self.color = tuple(max(0, min(255, int(channel))) for channel in rgb[:3])
        self.bg_type = BGType.COLOR

    def set_blur_strength(self, strength: int):
        self.blur_strength = max(1, min(50, int(strength)))


class SecondMonitorController:
    """Manage a background capture loop and its MJPEG server."""

    def __init__(self, host: str = "localhost", port: int = 8000):
        self.host = host
        self.port = int(port)
        self.streamer = MJPEGStreamer(port=self.port, host="0.0.0.0")
        self.bg_renderer = BackgroundRenderer()
        self.running = False
        self.thread: threading.Thread | None = None
        self._lock = threading.RLock()

    def start(self, bg_type: BGType = BGType.WEBCAM, source: str = "0") -> bool:
        with self._lock:
            if self.running:
                return True
            self.bg_renderer.bg_type = bg_type
            self.bg_renderer.source = source
            if not self.bg_renderer.initialize():
                print("[SecondMonitor] Failed to initialize background")
                return False
            self.running = True
            self.streamer.start()
            self.thread = threading.Thread(target=self._stream_loop, daemon=True, name="holo-background")
            self.thread.start()
        print(f"[SecondMonitor] Started on {self.host}:{self.port}")
        return True

    def stop(self):
        with self._lock:
            self.running = False
            thread = self.thread
            self.thread = None
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2)
        self.streamer.stop()
        self.bg_renderer.release()
        print("[SecondMonitor] Stopped")

    def _stream_loop(self):
        while self.running:
            try:
                frame = self.bg_renderer.get_frame(1280, 720)
                if frame:
                    self.streamer.push_frame(frame)
            except Exception as exc:
                print(f"[SecondMonitor] Stream error: {exc}")
            time.sleep(0.03)

    def set_background(self, bg_type: BGType, source: str = ""):
        with self._lock:
            self.bg_renderer.bg_type = bg_type
            if source:
                self.bg_renderer.source = source
            if self.running:
                if not self.bg_renderer.initialize():
                    print("[SecondMonitor] Failed to initialize new background")
