"""gui/holo.py — HoloWindow: Holographic gesture-controlled interface.

Captures hand landmarks from webcam using MediaPipe Hand Landmarker,
applies One Euro filtering for smooth tracking, and renders an interactive
holographic scene with gesture control.
"""

import cv2
import math
import numpy as np
import platform
import sys
import time
from pathlib import Path

# Add the repository root before importing the gui package when run as a script.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from mediapipe import Image as MPImage
    from mediapipe import ImageFormat
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision
    HAVE_MEDIAPIPE = True
except ImportError:
    HAVE_MEDIAPIPE = False

from PyQt6.QtCore import (
    QPointF, QRect, QTimer, pyqtSignal, QThread, QMutex, Qt,
)
from PyQt6.QtGui import (
    QColor, QImage, QPainter, QPen, QBrush,
)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel,
)

from gui.holo_filters import HandLandmarkFilter
from gui.holo_quality import AdaptiveResolution, PRESETS, get_preset
from gui.holo_targets import TargetRegistry, Target
from gui.holo_pointer import is_pointing, update_pointer, render_pointer
from gui.holo_scene import Scene
from gui.holo_fx import FXSystem
from gui.holo_bg import SecondMonitorController
from gui.theme import C
from gui.style import mono_font





class HoloCanvas(QWidget):
    """Widget that delegates painting to its owning HoloWindow."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setAutoFillBackground(False)

    def paintEvent(self, event):
        self.window.paint_canvas(event)

    def mousePressEvent(self, event):
        self.window.handle_canvas_mouse_press(event)

    def mouseReleaseEvent(self, event):
        self.window.handle_canvas_mouse_release(event)


class CaptureThread(QThread):
    """Background thread for webcam capture and hand detection."""

    frame_captured = pyqtSignal(QImage, object, object)  # image, hands, labels
    error_occurred = pyqtSignal(str)

    def __init__(self, camera, preset=None):
        super().__init__()
        self.camera = camera
        self.preset = preset or get_preset("medium")
        self.running = False
        self.mutex = QMutex()

    def run(self):
        """Main capture loop."""
        if not HAVE_MEDIAPIPE:
            self.error_occurred.emit("MediaPipe not installed")
            return

        cap = self.camera
        detector = None
        try:
            # Initialize MediaPipe Hand Landmarker
            base_options = mp_python.BaseOptions(
                model_asset_path=str(Path(__file__).parent.parent / "models" / "hand_landmarker.task")
            )
            options = vision.HandLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.VIDEO,
                num_hands=self.preset.max_hands,
                min_hand_detection_confidence=0.5,
                min_hand_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            detector = vision.HandLandmarker.create_from_options(options)

            hand_filter = HandLandmarkFilter(
                num_hands=self.preset.max_hands,
                min_cutoff=self.preset.min_cutoff,
                beta=self.preset.beta,
            )
            adaptive_resolution = AdaptiveResolution(self.preset.tracking_width)
            last_timestamp_ms = 0
            self.running = True

            while self.running:
                frame_started = time.monotonic()
                ret, frame = cap.read()
                if not ret:
                    self.msleep(10)
                    continue

                # Flip for mirror effect and convert to RGB
                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w = rgb.shape[:2]

                # Track on a smaller copy; keep the full-resolution frame for display.
                track_width = adaptive_resolution.width
                if w > track_width:
                    track_height = max(1, round(h * track_width / w))
                    tracking_rgb = cv2.resize(rgb, (track_width, track_height), interpolation=cv2.INTER_AREA)
                else:
                    tracking_rgb = rgb

                # Detect hands
                try:
                    tracking_started = time.monotonic()
                    mp_image = MPImage(image_format=ImageFormat.SRGB, data=tracking_rgb)
                    timestamp_ms = max(last_timestamp_ms + 1, int(tracking_started * 1000))
                    result = detector.detect_for_video(mp_image, timestamp_ms)
                    last_timestamp_ms = timestamp_ms
                    tracking_elapsed = max(time.monotonic() - tracking_started, 1e-3)
                    adaptive_resolution.update(1.0 / tracking_elapsed)

                    # Extract landmarks
                    raw_landmarks = []
                    labels = []
                    if result.hand_landmarks:
                        for hand_lms, handedness_entries in zip(result.hand_landmarks, result.handedness):
                            lms = np.array([(lm.x, lm.y, lm.z) for lm in hand_lms], dtype=float)
                            raw_landmarks.append(lms)
                            # MediaPipe Tasks returns a list of Category entries per hand.
                            category = handedness_entries[0] if handedness_entries else None
                            category_name = getattr(category, "category_name", "")
                            # Mirrored frame: MediaPipe Left is the user's right hand.
                            labels.append("R" if category_name == "Left" else "L")

                    # Apply One Euro filter
                    now = time.monotonic()
                    if raw_landmarks:
                        filtered = hand_filter.filter_landmarks(raw_landmarks, now)
                    else:
                        filtered = []

                    # QImage's RGB888 format must receive RGB bytes, not BGR.
                    h_frame, w_frame, _channels = rgb.shape
                    bytes_per_line = 3 * w_frame
                    qt_image = QImage(
                        rgb.data,
                        w_frame,
                        h_frame,
                        bytes_per_line,
                        QImage.Format.Format_RGB888,
                    )

                    # Emit signal with image, landmarks, and handedness labels
                    self.frame_captured.emit(qt_image.copy(), filtered, labels)

                except Exception as e:
                    self.error_occurred.emit(f"Tracking error: {e}")
                    self.msleep(50)
                    continue

                self.msleep(max(0, int(1000 / self.preset.target_fps - (time.monotonic() - frame_started) * 1000)))
        except KeyboardInterrupt:
            self.running = False
        except Exception as e:
            self.error_occurred.emit(f"Holo capture failed: {e}")
        finally:
            self.running = False
            if cap is not None:
                cap.release()
                self.camera = None
            if detector is not None:
                detector.close()


    def stop(self):
        """Stop the capture thread."""
        self.running = False
        if self.isRunning():
            self.wait()


class HoloWindow(QWidget):
    """Holographic gesture-controlled 3D visualization window."""

    def __init__(self, parent=None, quality="medium"):
        super().__init__(parent)
        self.quality = get_preset(quality)
        self.setWindowTitle("Holo Monitor")
        self.setStyleSheet("background-color: black;")

        # State
        self.scene = Scene()
        self.targets = TargetRegistry()
        self.image = None
        self.hands = []
        self.labels = []
        self.pointer = None  # PointerState
        self.prev = None
        self.menu = False
        self.theme = 0
        self.present = False  # Presentation mode (simplified UI)
        self.slides = []  # Slide list for presentation
        self.slide_idx = 0  # Current slide index
        self.grabs = {}  # pointer_index -> grab state
        self.now = time.monotonic()  # Current frame time
        self.fx = FXSystem()  # Visual effects
        self.second_monitor = SecondMonitorController(port=8000)  # Second monitor streaming

        # Capture thread
        self.capture_thread = None
        self.capture_error = None

        # UI
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.canvas = HoloCanvas(self)
        layout.addWidget(self.canvas)

        status_layout = QVBoxLayout()
        self.status_label = QLabel("Initializing...")
        self.status_label.setFont(mono_font(10))
        self.status_label.setStyleSheet(f"color: {C.TEXT};")
        status_layout.addWidget(self.status_label)
        layout.addLayout(status_layout)

        self.setLayout(layout)

        # Timer for rendering
        self.timer = QTimer()
        self.timer.timeout.connect(self.tick)
        self.timer.setInterval(self.quality.render_interval_ms)

        # Camera starts when the window is shown, avoiding camera permission
        # prompts during construction or when the window is never opened.

    def showEvent(self, event):
        super().showEvent(event)
        if not self.isFullScreen():
            QTimer.singleShot(0, self.showFullScreen)
        if self.capture_thread is None:
            self.start_capture()
        elif not self.capture_thread.isRunning():
            self.capture_thread.deleteLater()
            self.capture_thread = None
            self.start_capture()
        if not self.timer.isActive():
            self.timer.start(self.quality.render_interval_ms)

    def start_capture(self):
        """Start the webcam capture thread."""
        camera = self.open_camera()
        if camera is None:
            return

        self.capture_thread = CaptureThread(camera=camera, preset=self.quality)
        self.capture_thread.frame_captured.connect(self.on_frame)
        self.capture_thread.error_occurred.connect(self.on_capture_error)
        self.capture_thread.start()

    def open_camera(self):
        """Open the camera on the Qt main thread so macOS can request permission."""
        if not HAVE_MEDIAPIPE:
            self.on_capture_error("MediaPipe não instalado; instale com python3.12 -m pip install mediapipe")
            return None
        backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
        camera_indices = (0,) if sys.platform == "darwin" else (0, 1, 2, 3)
        for index in camera_indices:
            camera = None
            try:
                camera = cv2.VideoCapture(index, backend)
                if camera is None or not camera.isOpened():
                    if camera is not None:
                        camera.release()
                    continue
                camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                camera.set(cv2.CAP_PROP_FPS, self.quality.target_fps)
                for _ in range(20):
                    ok, frame = camera.read()
                    if ok and frame is not None:
                        print(f"[Holo] Camera {index} opened ({platform.machine()})")
                        return camera
                    from PyQt6.QtWidgets import QApplication
                    QApplication.processEvents()
                    time.sleep(0.05)
                camera.release()
            except KeyboardInterrupt:
                if camera is not None:
                    camera.release()
                raise
            except Exception as exc:
                print(f"[Holo] Camera {index} failed: {exc}")
                if camera is not None:
                    camera.release()

        self.on_capture_error(
            "AVFoundation não abriu a câmera 0. Confirme que Privacidade e Segurança > Câmera "
            "autoriza o app que iniciou o Python (Terminal, iTerm ou VS Code), feche apps que "
            "possam estar usando a câmera e tente novamente."
        )
        return None

    def on_frame(self, image: QImage, hands: list, labels: list):
        """Handle captured frame with landmarks."""
        self.image = image
        self.hands = hands
        self.labels = labels
        self.status_label.setText(
            f"{self.quality.name} | Hands: {len(hands)} | Objects: {len(self.scene.objects)}"
        )

    def on_capture_error(self, error: str):
        """Handle capture errors."""
        self.capture_error = error
        self.status_label.setText(f"Error: {error}")

    def tick(self):
        """Update and render one frame."""
        self.now = time.monotonic()
        dt = self.now - getattr(self, '_last_tick', self.now)
        self._last_tick = self.now
        
        # Update scene
        self.scene.step_all()
        
        # Update visual effects
        self.fx.update(dt)

        # Process hand gestures
        if self.hands:
            # Separate left and right hands
            left_hand = None
            right_hand = None
            
            for i, (hand, label) in enumerate(zip(self.hands, self.labels)):
                if label == "L":
                    left_hand = hand
                elif label == "R":
                    right_hand = hand
            
            # Right hand: pointer laser or grab
            if right_hand is not None:
                if is_pointing(right_hand):
                    # Pointer laser
                    self.pointer = update_pointer(
                        right_hand,
                        self.now,
                        self.targets,
                        self.canvas.width(),
                        self.canvas.height(),
                        self.pointer,
                    )
                else:
                    # Pinch/grab gesture
                    self.pointer = None
                    thumb_idx_dist = math.hypot(
                        right_hand[4, 0] - right_hand[8, 0],
                        right_hand[4, 1] - right_hand[8, 1],
                    )
                    pinching = thumb_idx_dist < 0.05
                    
                    if pinching:
                        self.handle_gesture_grip(0, right_hand, self.now)
                    else:
                        self.handle_gesture_release(0, self.now)
            else:
                self.handle_gesture_release(0, self.now)
            
            # Left hand: menu, secondary interactions
            if left_hand is not None:
                # Detect palm-up (menu) or other gestures
                self.update_left_hand(left_hand, self.now)
        else:
            self.pointer = None
            self.handle_gesture_release(0, self.now)

        # Request repaint
        self.canvas.update()

    def update_left_hand(self, hand, now: float):
        """Handle left hand gestures (menu, UI control)."""
        # Detect open hand (all fingers extended)
        def span(a, b):
            return math.hypot(hand[a, 0] - hand[b, 0], hand[a, 1] - hand[b, 1])
        
        # Count extended fingers
        fingers = [
            hand[8, 1] < hand[6, 1],      # index
            hand[12, 1] < hand[10, 1],    # middle
            hand[16, 1] < hand[14, 1],    # ring
            hand[20, 1] < hand[18, 1],    # pinky
            hand[4, 0] < hand[3, 0],      # thumb
        ]
        
        extended = sum(fingers)
        
        # Open hand (all 5 extended) = toggle menu
        if extended >= 4:
            if not hasattr(self, '_menu_toggled_at') or now - self._menu_toggled_at > 0.5:
                self.menu = not self.menu
                self._menu_toggled_at = now
        
        # Closed fist (0-1 extended) = close menu
        if extended <= 1:
            self.menu = False

    def add_target(
        self,
        key,
        shape,
        on_click=None,
        on_hold=None,
        hold_time=0.0,
        z=0,
        data=None,
    ):
        """Register a clickable target."""
        return self.targets.add(key, shape, on_click, on_hold, hold_time, z, data)

    def target_at(self, p: QPointF) -> Target | None:
        """Get topmost target at point p."""
        return self.targets.hit_test(p, self.canvas.width(), self.canvas.height())

    def clear_targets(self):
        """Clear all targets (call at start of paintEvent)."""
        self.targets.clear()

    def handle_gesture_grip(self, hand_idx: int, hand, now: float):
        """Handle pinch gesture (grab)."""
        if hand is None:
            if hand_idx in self.grabs:
                del self.grabs[hand_idx]
            return

        # Pinch detected
        p = QPointF(hand[9, 0] * self.canvas.width(), hand[9, 1] * self.canvas.height())  # thumb tip
        
        # Check if starting new grab
        if hand_idx not in self.grabs:
            target = self.target_at(p)
            if target:
                self.grabs[hand_idx] = {
                    "target": target,
                    "start": now,
                    "pos": p,
                    "trail": [(now, p)],
                }
                if target.on_click:
                    target.on_click()
            else:
                # Grab object in scene
                obj = self.scene.pick(p, self.canvas.width(), self.canvas.height())
                if obj:
                    self.grabs[hand_idx] = {
                        "object": obj,
                        "start": now,
                        "pos": p,
                        "trail": [(now, p)],
                    }
                    obj.held = True
        else:
            # Update existing grab
            grab = self.grabs[hand_idx]
            grab["pos"] = p
            grab["trail"].append((now, p))
            grab["trail"] = grab["trail"][-6:]  # Keep last 6 positions

            # Move object if held
            if "object" in grab:
                obj = grab["object"]
                obj.pos = (p.x() / self.canvas.width(), p.y() / self.canvas.height())

    def handle_gesture_release(self, hand_idx: int, now: float):
        """Handle release of pinch gesture."""
        if hand_idx not in self.grabs:
            return

        grab = self.grabs[hand_idx]
        
        # Calculate velocity for throw
        if len(grab["trail"]) >= 2:
            (t0, p0), (t1, p1) = grab["trail"][0], grab["trail"][-1]
            dt = max(t1 - t0, 1e-3)
            vx = (p1.x() - p0.x()) / dt
            vy = (p1.y() - p0.y()) / dt
        else:
            vx, vy = 0, 0

        # Apply velocity to object
        if "object" in grab:
            obj = grab["object"]
            obj.held = False
            obj.spin = [vy * 0.008, vx * 0.008]

        del self.grabs[hand_idx]

    def paint_canvas(self, event):
        """Render camera frames and holograms onto the visible canvas."""
        painter = QPainter(self.canvas)
        W, H = self.canvas.width(), self.canvas.height()
        if self.image is None:
            painter.fillRect(0, 0, W, H, QColor(0, 0, 0))
            painter.end()
            return

        # Clear targets at start of frame
        self.clear_targets()

        # Cover the canvas without stretching the camera image's aspect ratio.
        target_ratio = W / max(H, 1)
        image_ratio = self.image.width() / max(self.image.height(), 1)
        if image_ratio > target_ratio:
            draw_h = H
            draw_w = int(H * image_ratio)
        else:
            draw_w = W
            draw_h = int(W / image_ratio)
        draw_x = (W - draw_w) // 2
        draw_y = (H - draw_h) // 2
        painter.drawImage(QRect(draw_x, draw_y, draw_w, draw_h), self.image)

        # Draw holographic objects
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        painter.setBrush(QBrush(QColor(0, 255, 255, 30)))
        painter.setPen(QPen(QColor(0, 255, 255, 200), 1))

        for obj in self.scene.objects:
            center = obj.screen_center(W, H)
            radius = obj.radius(W, H)
            painter.drawEllipse(center, radius, radius)
            
            # Register as target for interaction
            self.add_target(
                ("object", obj.name),
                (center, radius),
                z=1,
                data={"object": obj}
            )

        # Draw menu (placeholder)
        if self.menu:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            painter.setPen(QPen(QColor(0, 255, 255, 200), 2))
            painter.setBrush(QBrush())
            
            # Radial menu items
            menu_items = ["Load", "Theme", "Save", "Settings"]
            angle_step = 360 / len(menu_items)
            radius = min(W, H) * 0.15
            center_x, center_y = W / 2, H / 2
            
            for i, label in enumerate(menu_items):
                angle = (i * angle_step - 90) * 3.14159 / 180
                x = center_x + radius * math.cos(angle)
                y = center_y + radius * math.sin(angle)
                item_radius = min(W, H) * 0.05
                
                painter.drawEllipse(QPointF(x, y), item_radius, item_radius)
                
                # Register as target
                self.add_target(
                    ("menu", label),
                    (QPointF(x, y), item_radius),
                    on_click=lambda l=label: self.on_menu_click(l),
                    z=2
                )

        # Draw pointer laser (if active)
        if self.pointer:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            render_pointer(painter, self.pointer)
        
        # Draw visual effects (particles, bursts, etc)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        self.fx.render(painter, W, H)

        painter.end()

    def handle_canvas_mouse_press(self, event):
        """Handle mouse click on the canvas."""
        p = event.position()
        target = self.target_at(p)
        if target and target.on_click:
            target.on_click()

    def handle_canvas_mouse_release(self, event):
        """Handle mouse release on the canvas."""
        return None

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.close()
            return
        super().keyPressEvent(event)

    def on_menu_click(self, label: str):
        """Handle menu item click."""
        self.status_label.setText(f"Menu: {label}")
        # TODO: Implement menu actions

    def command(self, cmd: dict):
        """Handle commands from holo_control tool (voice interface).
        
        Args:
            cmd: Dict with 'action' and optional 'value'
                 Actions: theme, scene, card, snapshot, load_model, explode, present
        """
        action = cmd.get("action", "").lower().strip()
        value = cmd.get("value", "").strip()
        
        try:
            if action == "theme":
                # Switch theme: Stark, Reactor, Wanda, Matrix
                self.theme = max(0, min(3, {"stark": 0, "reactor": 1, "wanda": 2, "matrix": 3}.get(value.lower(), 0)))
                self.status_label.setText(f"Theme: {value}")
                
            elif action == "quality":
                preset = PRESETS.get(value.lower())
                if preset is None:
                    self.status_label.setText("Quality: low, medium, high or ultra")
                else:
                    self.set_quality(preset.name.lower())

            elif action == "scene":
                # Load scene by name
                self.load_scene(value)
                
            elif action == "card":
                # Create card with message
                self.push_card("Voice", value)
                
            elif action == "snapshot":
                # Take screenshot
                self.take_snapshot()
                
            elif action == "load_model":
                # Load 3D model by name
                self.load_by_name(value)
                
            elif action == "explode":
                # Toggle explosion effect
                if value.lower() in ("on", "true", "1"):
                    self.scene.selected.explode = 0.8 if self.scene.selected else 0
                else:
                    if self.scene.selected:
                        self.scene.selected.explode = 0
                self.status_label.setText(f"Explode: {value}")
                
            elif action == "present":
                # Toggle presentation mode
                if value.lower() in ("on", "true", "1"):
                    self.present = True
                else:
                    self.present = False
                self.status_label.setText(f"Presentation: {'ON' if self.present else 'OFF'}")
                
            elif action == "second_monitor":
                # Control second monitor streaming
                if value.lower() in ("on", "webcam"):
                    self.start_second_monitor("webcam")
                elif value.lower() == "blur":
                    self.start_second_monitor("blur")
                elif value.lower() in ("off", "stop"):
                    self.stop_second_monitor()
                else:
                    self.set_second_monitor_background(value)
                
            else:
                self.status_label.setText(f"Unknown action: {action}")
                
        except Exception as e:
            self.status_label.setText(f"Error: {str(e)}")

    def set_quality(self, name: str):
        """Apply a quality preset and restart tracking with its settings."""
        preset = get_preset(name)
        changed = preset != self.quality
        self.quality = preset
        self.timer.setInterval(preset.render_interval_ms)
        if changed and self.capture_thread and self.capture_thread.isRunning():
            self.capture_thread.stop()
            self.capture_thread.deleteLater()
            self.capture_thread = None
        elif changed and self.capture_thread is not None:
            self.capture_thread.deleteLater()
            self.capture_thread = None
        if changed and self.isVisible():
            self.start_capture()
        self.status_label.setText(f"Quality: {preset.name}")
        self.canvas.update()

    def load_scene(self, name: str):
        """Load a scene by name from JSON or built-in presets."""
        from gui.holo_scenes import load_scene_or_builtin
        
        result = load_scene_or_builtin(name)
        if result:
            new_scene, theme = result
            self.scene = new_scene
            self.theme = theme
            self.status_label.setText(f"Scene loaded: {name}")
            self.canvas.update()
        else:
            self.status_label.setText(f"Scene not found: {name}")

    def save_scene(self, name: str = "ultima"):
        """Save current scene to file."""
        from gui.holo_scenes import save_scene
        
        if save_scene(self.scene, self.theme, name):
            self.status_label.setText(f"Scene saved: {name}")
        else:
            self.status_label.setText(f"Failed to save scene: {name}")

    def push_card(self, title: str, body: str = ""):
        """Create a floating card (placeholder)."""
        self.status_label.setText(f"Card: {title}")
        # TODO: Implement card system

    def take_snapshot(self):
        """Take screenshot and save to file (placeholder)."""
        self.status_label.setText("Snapshot taken")
        # TODO: Implement screenshot save

    def load_by_name(self, name: str):
        """Load a 3D model by name (placeholder)."""
        self.status_label.setText(f"Loading model: {name}")
        # TODO: Implement model loading

    def take_snapshot(self):
        """Take screenshot and save to file."""
        from pathlib import Path
        import datetime
        
        if self.image is None:
            self.status_label.setText("No frame to capture")
            return
        
        # Save to ~/Pictures/mark-lviii/
        pics_dir = Path.home() / "Pictures" / "mark-lviii"
        pics_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = pics_dir / f"holo_{timestamp}.png"
        
        if self.image.save(str(filepath)):
            self.status_label.setText(f"Snapshot: {filepath.name}")
            self.fx.step(self.width() // 2, self.height() // 2, size=100, color=(0, 255, 255), lifetime=0.5)
        else:
            self.status_label.setText("Snapshot failed")

    def next_slide(self):
        """Go to next slide in presentation mode."""
        if self.present and len(self.slides) > 0:
            self.slide_idx = (self.slide_idx + 1) % len(self.slides)
            self.fx.ripple(self.width() // 2, self.height() // 2, speed=400, color=(0, 200, 255))
            self.status_label.setText(f"Slide {self.slide_idx + 1}/{len(self.slides)}")

    def prev_slide(self):
        """Go to previous slide in presentation mode."""
        if self.present and len(self.slides) > 0:
            self.slide_idx = (self.slide_idx - 1) % len(self.slides)
            self.fx.ripple(self.width() // 2, self.height() // 2, speed=400, color=(200, 0, 255))
            self.status_label.setText(f"Slide {self.slide_idx + 1}/{len(self.slides)}")

    def start_presentation(self, slides: list = None):
        """Start presentation mode with optional slide list.
        
        Args:
            slides: List of slide data (scenes, images, etc)
        """
        self.present = True
        self.slides = slides or []
        self.slide_idx = 0
        self.menu = False  # Hide menu in presentation
        self.status_label.setText(f"Presentation started: {len(self.slides)} slides")
        self.fx.burst(self.width() // 2, self.height() // 2, count=30, speed=600, color=(0, 255, 255))

    def end_presentation(self):
        """End presentation mode."""
        self.present = False
        self.slides = []
        self.slide_idx = 0
        self.status_label.setText("Presentation ended")
        self.fx.burst(self.width() // 2, self.height() // 2, count=20, speed=400, color=(255, 0, 255))

    def start_second_monitor(self, bg_type: str = "webcam"):
        """Start second monitor streaming.
        
        Args:
            bg_type: Background type (webcam, blur, color, image)
        """
        try:
            from gui.holo_bg import BGType
            
            bg_map = {
                "webcam": BGType.WEBCAM,
                "blur": BGType.BLUR,
                "color": BGType.COLOR,
                "image": BGType.IMAGE,
            }
            
            bg = bg_map.get(bg_type.lower(), BGType.WEBCAM)
            self.second_monitor.start(bg_type=bg)
            self.status_label.setText(f"Second monitor: {bg_type}")
        except Exception as e:
            self.status_label.setText(f"Second monitor error: {str(e)}")

    def stop_second_monitor(self):
        """Stop second monitor streaming."""
        self.second_monitor.stop()
        self.status_label.setText("Second monitor stopped")

    def set_second_monitor_background(self, bg_type: str):
        """Change second monitor background."""
        try:
            from gui.holo_bg import BGType
            
            bg_map = {
                "webcam": BGType.WEBCAM,
                "blur": BGType.BLUR,
                "color": BGType.COLOR,
            }
            
            bg = bg_map.get(bg_type.lower(), BGType.WEBCAM)
            self.second_monitor.set_background(bg)
            self.status_label.setText(f"Second monitor BG: {bg_type}")
        except Exception as e:
            self.status_label.setText(f"Error: {str(e)}")

    def closeEvent(self, event):
        """Clean up on close."""
        self.timer.stop()
        if self.capture_thread:
            self.capture_thread.stop()
            self.capture_thread.deleteLater()
            self.capture_thread = None
        super().closeEvent(event)


if __name__ == "__main__":
    from PyQt6.QtWidgets import QApplication
    app = QApplication([])
    window = HoloWindow()
    window.showFullScreen()
    app.exec()
