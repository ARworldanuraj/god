"""
GALACTIC YouTube Downloader v1.0.1 - Enhanced Settings Edition
Created by ANURAJ ROY
Version: 1.0.1
Enhanced with comprehensive splash screen customization and improved settings
New Features:
- Customizable splash screen font and size
- Adjustable splash screen dimensions
- Toggle background overlay on/off
- Auto-disable overlay when image/GIF is selected
- Customizable text colors for splash screen
- Enhanced settings organization
- All improvements and fixes from v2.2
"""

import sys
import os
import re
import json
import logging
import tempfile
import subprocess
import threading
import traceback
import urllib.request
import zipfile
import csv
import shutil
import platform
import requests
import functools
import queue
from datetime import datetime, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional, Tuple, Any

# PyQt5 Imports
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QFileDialog, QComboBox, QProgressBar, QTableWidget,
    QTableWidgetItem, QHeaderView, QTextEdit, QMessageBox, QCheckBox, QDialog,
    QDialogButtonBox, QTabWidget, QMenu, QAction, QSystemTrayIcon, QSpinBox,
    QFontComboBox, QColorDialog, QScrollArea, QFrame, QDateTimeEdit, QInputDialog,
    QSlider, QSplitter, QGroupBox, QGraphicsRectItem, QGraphicsOpacityEffect, QGridLayout, QShortcut, QStatusBar, QToolBar,
    QStyleFactory, QGraphicsDropShadowEffect, QListWidget, QListWidgetItem,
    QGraphicsView, QDoubleSpinBox, QGraphicsScene, QGraphicsPixmapItem, QRubberBand, QProgressDialog
)
from PyQt5.QtGui import (
    QPixmap, QIcon, QFont, QColor, QKeySequence, QDesktopServices, QImage, 
    QPainter, QPen, QPalette, QBrush, QLinearGradient, QRadialGradient, QPainterPath,
    QMovie, QTransform
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QUrl, QTimer, QTranslator, QLocale, QLibraryInfo,
    QSize, QPropertyAnimation, QEasingCurve, QRect, QPoint, pyqtProperty, QRectF,
    QMetaObject, Q_ARG  # NEW IMPORTS
)
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtMultimediaWidgets import QVideoWidget

import psutil
import yt_dlp

try:
    from plyer import notification
except ImportError:
    notification = None

# ==================== CONSTANTS & CONFIGURATION ====================
VERSION = "1.0.1"
APP_NAME = "GALACTIC YOUTUBE DOWNLOADER"
AUTHOR = "ANURAJ ROY"

def resource_path(relative_path: str) -> str:
    """Get absolute path to resource for PyInstaller compatibility"""
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath(os.path.dirname(__file__)), relative_path)

SCRIPT_DIR = resource_path("")
CONFIG_FILE = os.path.join(SCRIPT_DIR, "ytd_config.json")
LOG_FILE = os.path.join(SCRIPT_DIR, "youtube_downloader.log")
LAST_STATE_FILE = os.path.join(SCRIPT_DIR, "ytd_last_state.json")
THUMB_CACHE_DIR = os.path.join(SCRIPT_DIR, "thumb_cache")
os.makedirs(THUMB_CACHE_DIR, exist_ok=True)
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--disable-logging"

CREATE_NO_WINDOW = 0x08000000 if platform.system() == "Windows" else 0

# Logging Configuration
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger()

# Modern Color Schemes
MODERN_DARK_THEME = {
    "primary": "#1e1e2e",
    "secondary": "#2a2a3e",
    "accent": "#6366f1",
    "accent_hover": "#818cf8",
    "success": "#10b981",
    "error": "#ef4444",
    "warning": "#f59e0b",
    "text": "#f8fafc",
    "text_secondary": "#cbd5e1",
    "border": "#3f3f55",
    "shadow": "rgba(0, 0, 0, 0.5)"
}

MODERN_LIGHT_THEME = {
    "primary": "#ffffff",
    "secondary": "#f1f5f9",
    "accent": "#6366f1",
    "accent_hover": "#818cf8",
    "success": "#10b981",
    "error": "#ef4444",
    "warning": "#f59e0b",
    "text": "#0f172a",
    "text_secondary": "#475569",
    "border": "#cbd5e1",
    "shadow": "rgba(0, 0, 0, 0.1)"
}


# ==================== PERFORMANCE UTILITIES ====================
class NavigationDebouncer:
    """Debounce rapid navigation to prevent UI freezing"""
    def __init__(self, delay_ms=150):
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.delay = delay_ms
        self.pending_callback = None
    
    def debounce(self, callback):
        """Debounce a callback function"""
        self.pending_callback = callback
        self.timer.timeout.connect(self._execute)
        self.timer.start(self.delay)
    
    def _execute(self):
        if self.pending_callback:
            self.pending_callback()
            self.pending_callback = None

class ThumbnailCache:
    """Smart thumbnail existence cache to avoid repeated disk I/O"""
    def __init__(self, max_size=500):
        self.cache = {}  # video_id -> (exists, path, timestamp)
        self.max_size = max_size
    
    def check_exists(self, video_id: str, thumb_path: str) -> bool:
        """Check if thumbnail exists with caching"""
        now = datetime.now().timestamp()
        
        # Check cache first
        if video_id in self.cache:
            exists, path, timestamp = self.cache[video_id]
            # Cache valid for 5 minutes
            if now - timestamp < 300:
                return exists
        
        # Actually check disk
        exists = os.path.exists(thumb_path)
        
        # Update cache
        if len(self.cache) >= self.max_size:
            # Remove oldest entry
            oldest = min(self.cache.items(), key=lambda x: x[1][2])
            del self.cache[oldest[0]]
        
        self.cache[video_id] = (exists, thumb_path, now)
        return exists
    
    def invalidate(self, video_id: str):
        """Invalidate cache entry"""
        if video_id in self.cache:
            del self.cache[video_id]
    
    def clear(self):
        """Clear entire cache"""
        self.cache.clear()

class VideoEditorDialog(QDialog):
    """Advanced video editor with text overlay, effects, and trimming"""
    
    def __init__(self, video_path: str, crop_data: Optional[Dict] = None, parent=None):
        super().__init__(parent)
        self.video_path = video_path
        self.crop_data = crop_data
        self.edited_video_path = None
        
        # Video properties
        self.video_duration = 0
        self.current_position = 0
        self.is_playing = False
        
        # Text overlays
        self.text_overlays = []  # List of {text, x, y, font, size, color, start, end}
        
        # Effects
        self.effects = {
            'brightness': 0,
            'contrast': 0,
            'saturation': 0,
            'vignette': 0
        }
        
        # Trim points
        self.trim_start = 0
        self.trim_end = 0
        
        # VLC player
        self.vlc_instance = None
        self.vlc_player = None
        self.vlc_widget = None
        
        self.setWindowTitle("ðŸŽ¬ Advanced Video Editor")
        self.setMinimumSize(1200, 800)
        self.setModal(True)
        
        self.init_ui()
        self.load_video()
    
    def init_ui(self):
        """Initialize editor UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)
        
        # Title
        title = QLabel("ðŸŽ¬ Advanced Video Editor")
        title.setStyleSheet("""
            QLabel {
                font-size: 20px;
                font-weight: bold;
                color: #6366f1;
                padding: 10px;
            }
        """)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Main content area (video + controls)
        content_splitter = QSplitter(Qt.Horizontal)
        
        # Left: Video preview
        video_container = QWidget()
        video_layout = QVBoxLayout(video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)
        
        # Video widget
        self.vlc_widget = QFrame()
        self.vlc_widget.setMinimumSize(800, 450)
        self.vlc_widget.setStyleSheet("""
            QFrame {
                background-color: #000000;
                border: 2px solid #6366f1;
                border-radius: 12px;
            }
        """)
        video_layout.addWidget(self.vlc_widget)
        
        # Playback controls
        playback_group = QGroupBox("â–¶ï¸ Playback Controls")
        playback_group.setStyleSheet(self.get_groupbox_style())
        playback_layout = QHBoxLayout(playback_group)
        
        self.play_pause_btn = ModernButton("â–¶ï¸ Play")
        self.play_pause_btn.clicked.connect(self.toggle_playback)
        playback_layout.addWidget(self.play_pause_btn)
        
        self.stop_btn = ModernButton("â¹ï¸ Stop")
        self.stop_btn.clicked.connect(self.stop_playback)
        playback_layout.addWidget(self.stop_btn)
        
        # Volume
        volume_label = QLabel("🔊")
        volume_label.setStyleSheet("color: #f8fafc; font-size: 14px;")
        playback_layout.addWidget(volume_label)
        
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(50)
        self.volume_slider.setMaximumWidth(150)
        self.volume_slider.setStyleSheet(self.get_slider_style())
        self.volume_slider.valueChanged.connect(self.set_volume)
        playback_layout.addWidget(self.volume_slider)
        
        playback_layout.addStretch()
        
        # Time display
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setStyleSheet("color: #f8fafc; font-weight: bold; font-size: 14px;")
        playback_layout.addWidget(self.time_label)
        
        video_layout.addWidget(playback_group)
        
        # Timeline/Trimmer
        trim_group = QGroupBox("✂️ Trim Video")
        trim_group.setStyleSheet(self.get_groupbox_style())
        trim_layout = QVBoxLayout(trim_group)
        
        # Seek slider
        self.seek_slider = QSlider(Qt.Horizontal)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.setValue(0)
        self.seek_slider.setStyleSheet(self.get_slider_style())
        self.seek_slider.sliderMoved.connect(self.seek_video)
        trim_layout.addWidget(self.seek_slider)
        
        # Trim controls
        trim_controls = QHBoxLayout()
        
        trim_controls.addWidget(QLabel("Start:"))
        self.trim_start_label = QLabel("00:00")
        self.trim_start_label.setStyleSheet("color: #10b981; font-weight: bold;")
        trim_controls.addWidget(self.trim_start_label)
        
        self.set_trim_start_btn = ModernButton("Set Start")
        self.set_trim_start_btn.clicked.connect(self.set_trim_start)
        trim_controls.addWidget(self.set_trim_start_btn)
        
        trim_controls.addStretch()
        
        trim_controls.addWidget(QLabel("End:"))
        self.trim_end_label = QLabel("00:00")
        self.trim_end_label.setStyleSheet("color: #ef4444; font-weight: bold;")
        trim_controls.addWidget(self.trim_end_label)
        
        self.set_trim_end_btn = ModernButton("Set End")
        self.set_trim_end_btn.clicked.connect(self.set_trim_end)
        trim_controls.addWidget(self.set_trim_end_btn)
        
        trim_layout.addLayout(trim_controls)
        video_layout.addWidget(trim_group)
        
        content_splitter.addWidget(video_container)
        
        # Right: Effects & Text panel
        effects_panel = QWidget()
        effects_layout = QVBoxLayout(effects_panel)
        effects_layout.setContentsMargins(0, 0, 0, 0)
        
        # Text overlays
        text_group = QGroupBox("📝 Text Overlays")
        text_group.setStyleSheet(self.get_groupbox_style())
        text_layout = QVBoxLayout(text_group)

        self.add_text_btn = ModernButton("➕ Add Text Overlay")
        self.add_text_btn.clicked.connect(self.add_text_overlay)
        text_layout.addWidget(self.add_text_btn)
        
        # Text overlays list
        self.text_list = QListWidget()
        self.text_list.setStyleSheet("""
            QListWidget {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                color: #f8fafc;
                padding: 5px;
            }
            QListWidget::item {
                padding: 8px;
                border-radius: 6px;
                margin: 2px;
            }
            QListWidget::item:selected {
                background-color: #6366f1;
            }
        """)
        self.text_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.text_list.customContextMenuRequested.connect(self.show_text_context_menu)
        text_layout.addWidget(self.text_list)
        
        effects_layout.addWidget(text_group)
        
        # Video effects
        effects_group = QGroupBox("✨ Video Effects")
        effects_group.setStyleSheet(self.get_groupbox_style())
        effects_grid = QGridLayout(effects_group)
        
        # Brightness
        effects_grid.addWidget(QLabel("Brightness:"), 0, 0)
        self.brightness_slider = QSlider(Qt.Horizontal)
        self.brightness_slider.setRange(-100, 100)
        self.brightness_slider.setValue(0)
        self.brightness_slider.setStyleSheet(self.get_slider_style())
        self.brightness_slider.valueChanged.connect(lambda v: self.update_effect('brightness', v))
        effects_grid.addWidget(self.brightness_slider, 0, 1)
        self.brightness_label = QLabel("0")
        self.brightness_label.setStyleSheet("color: #f8fafc; font-weight: bold;")
        effects_grid.addWidget(self.brightness_label, 0, 2)
        
        # Contrast
        effects_grid.addWidget(QLabel("Contrast:"), 1, 0)
        self.contrast_slider = QSlider(Qt.Horizontal)
        self.contrast_slider.setRange(-100, 100)
        self.contrast_slider.setValue(0)
        self.contrast_slider.setStyleSheet(self.get_slider_style())
        self.contrast_slider.valueChanged.connect(lambda v: self.update_effect('contrast', v))
        effects_grid.addWidget(self.contrast_slider, 1, 1)
        self.contrast_label = QLabel("0")
        self.contrast_label.setStyleSheet("color: #f8fafc; font-weight: bold;")
        effects_grid.addWidget(self.contrast_label, 1, 2)
        
        # Saturation
        effects_grid.addWidget(QLabel("Saturation:"), 2, 0)
        self.saturation_slider = QSlider(Qt.Horizontal)
        self.saturation_slider.setRange(-100, 100)
        self.saturation_slider.setValue(0)
        self.saturation_slider.setStyleSheet(self.get_slider_style())
        self.saturation_slider.valueChanged.connect(lambda v: self.update_effect('saturation', v))
        effects_grid.addWidget(self.saturation_slider, 2, 1)
        self.saturation_label = QLabel("0")
        self.saturation_label.setStyleSheet("color: #f8fafc; font-weight: bold;")
        effects_grid.addWidget(self.saturation_label, 2, 2)
        
        # Vignette
        effects_grid.addWidget(QLabel("Vignette:"), 3, 0)
        self.vignette_slider = QSlider(Qt.Horizontal)
        self.vignette_slider.setRange(0, 100)
        self.vignette_slider.setValue(0)
        self.vignette_slider.setStyleSheet(self.get_slider_style())
        self.vignette_slider.valueChanged.connect(lambda v: self.update_effect('vignette', v))
        effects_grid.addWidget(self.vignette_slider, 3, 1)
        self.vignette_label = QLabel("0")
        self.vignette_label.setStyleSheet("color: #f8fafc; font-weight: bold;")
        effects_grid.addWidget(self.vignette_label, 3, 2)
        
        # Reset button
        reset_effects_btn = ModernButton("🔄 Reset All Effects")
        reset_effects_btn.clicked.connect(self.reset_effects)
        effects_grid.addWidget(reset_effects_btn, 4, 0, 1, 3)
        
        effects_layout.addWidget(effects_group)
        effects_layout.addStretch()
        
        content_splitter.addWidget(effects_panel)
        content_splitter.setStretchFactor(0, 3)
        content_splitter.setStretchFactor(1, 1)
        
        layout.addWidget(content_splitter, 1)
        
        # Action buttons
        action_layout = QHBoxLayout()
        
        preview_btn = ModernButton("🔍 Preview Changes")
        preview_btn.clicked.connect(self.preview_changes)
        action_layout.addWidget(preview_btn)
        
        self.export_btn = ModernButton("📤 Export Video")
        self.export_btn.clicked.connect(self.export_video)
        action_layout.addWidget(self.export_btn)

        cancel_btn = ModernButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        action_layout.addWidget(cancel_btn)
        
        layout.addLayout(action_layout)
        
        # Style
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
            }
            QLabel {
                color: #f8fafc;
            }
        """)
        
        # Update timer for playback position
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_playback_position)
        self.update_timer.start(100)
    
    def get_groupbox_style(self) -> str:
        """Get styled groupbox CSS"""
        return """
            QGroupBox {
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 12px;
                margin-top: 10px;
                padding: 15px;
                font-weight: bold;
                color: #f8fafc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 5px;
                color: #6366f1;
            }
        """
    
    def get_slider_style(self) -> str:
        """Get styled slider CSS"""
        return """
            QSlider::groove:horizontal {
                border: none;
                height: 6px;
                background: #3f3f55;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #6366f1;
                border: none;
                width: 14px;
                height: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }
            QSlider::handle:horizontal:hover {
                background: #818cf8;
            }
        """
    
    def load_video(self):
        """Load video in VLC player"""
        try:
            import vlc
            
            # Create VLC instance
            vlc_args = [
                '--no-xlib',
                '--quiet',
                '--no-video-title-show',
            ]
            
            self.vlc_instance = vlc.Instance(' '.join(vlc_args))
            self.vlc_player = self.vlc_instance.media_player_new()
            
            # Set video widget
            QApplication.processEvents()
            
            system_name = platform.system()
            if system_name == "Windows":
                self.vlc_player.set_hwnd(int(self.vlc_widget.winId()))
            elif system_name == "Darwin":
                self.vlc_player.set_nsobject(int(self.vlc_widget.winId()))
            else:
                self.vlc_player.set_xwindow(int(self.vlc_widget.winId()))
            
            # Load media
            media = self.vlc_instance.media_new(self.video_path)
            self.vlc_player.set_media(media)
            self.vlc_player.audio_set_volume(50)
            
            # âœ… FIX: Force aspect ratio to fill entire widget (no black bars)
            self.vlc_player.video_set_aspect_ratio(None)  # Auto aspect
            self.vlc_player.video_set_scale(0)  # Best fit
            
            # Get duration
            self.vlc_player.play()
            QTimer.singleShot(500, self.get_duration)
            
            logger.info("âœ… Video editor VLC initialized")
        
        except ImportError:
            QMessageBox.critical(
                self, "VLC Required",
                "VLC is required for video editing.\n\n"
                "Install with:\npip install python-vlc"
            )
            self.reject()
        
        except Exception as e:
            logger.error(f"Video editor load error: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load video:\n{e}")
            self.reject()
    
    def get_duration(self):
        """Get video duration"""
        if self.vlc_player:
            self.video_duration = self.vlc_player.get_length() / 1000.0  # Convert to seconds
            self.trim_end = self.video_duration
            self.trim_end_label.setText(self.format_time(self.trim_end))
            self.vlc_player.pause()
    
    def toggle_playback(self):
        """Toggle play/pause"""
        if not self.vlc_player:
            return
        
        if self.is_playing:
            self.vlc_player.pause()
            self.play_pause_btn.setText("💀 Play")
            self.is_playing = False
        else:
            self.vlc_player.play()
            self.play_pause_btn.setText("⏸️  Pause")
            self.is_playing = True
    
    def stop_playback(self):
        """Stop playback"""
        if self.vlc_player:
            self.vlc_player.stop()
            self.play_pause_btn.setText("💀 Play")
            self.is_playing = False
            self.seek_slider.setValue(0)
    
    def set_volume(self, value: int):
        """Set playback volume"""
        if self.vlc_player:
            self.vlc_player.audio_set_volume(value)
    
    def seek_video(self, value: int):
        """Seek to position"""
        if self.vlc_player and self.video_duration > 0:
            position = value / 1000.0
            self.vlc_player.set_position(position)
    
    def update_playback_position(self):
        """Update playback position"""
        if self.vlc_player and self.is_playing:
            position = self.vlc_player.get_position()
            self.seek_slider.blockSignals(True)
            self.seek_slider.setValue(int(position * 1000))
            self.seek_slider.blockSignals(False)
            
            current_time = self.vlc_player.get_time() / 1000.0
            self.time_label.setText(f"{self.format_time(current_time)} / {self.format_time(self.video_duration)}")
    
    def set_trim_start(self):
        """Set trim start point"""
        if self.vlc_player:
            self.trim_start = self.vlc_player.get_time() / 1000.0
            self.trim_start_label.setText(self.format_time(self.trim_start))
            logger.info(f"Trim start set to {self.trim_start:.2f}s")
    
    def set_trim_end(self):
        """Set trim end point"""
        if self.vlc_player:
            self.trim_end = self.vlc_player.get_time() / 1000.0
            self.trim_end_label.setText(self.format_time(self.trim_end))
            logger.info(f"Trim end set to {self.trim_end:.2f}s")
    
    def format_time(self, seconds: float) -> str:
        """Format time for display"""
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes:02d}:{secs:02d}"
    
    def add_text_overlay(self):
        """Open text overlay dialog"""
        dialog = TextOverlayDialog(self.video_duration, self)
        if dialog.exec_() == QDialog.Accepted:
            overlay = dialog.get_overlay_data()
            if overlay:
                self.text_overlays.append(overlay)
                self.update_text_list()
                logger.info(f"Added text overlay: {overlay['text']}")
    
    def update_text_list(self):
        """Update text overlays list"""
        self.text_list.clear()
        for i, overlay in enumerate(self.text_overlays):
            item_text = f"{overlay['text']} ({self.format_time(overlay['start'])} - {self.format_time(overlay['end'])})"
            item = QListWidgetItem(item_text)
            item.setData(Qt.UserRole, i)
            self.text_list.addItem(item)
    
    def show_text_context_menu(self, position):
        """Show context menu for text overlays"""
        item = self.text_list.itemAt(position)
        if not item:
            return
        
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background-color: #2a2a3e;
                color: #f8fafc;
                border: 2px solid #6366f1;
                border-radius: 8px;
            }
            QMenu::item:selected {
                background-color: #6366f1;
            }
        """)

        edit_action = menu.addAction("✏️ Edit")
        delete_action = menu.addAction("🗑️ Delete")

        action = menu.exec_(self.text_list.viewport().mapToGlobal(position))
        index = item.data(Qt.UserRole)
        
        if action == edit_action:
            overlay = self.text_overlays[index]
            dialog = TextOverlayDialog(self.video_duration, self, overlay)
            if dialog.exec_() == QDialog.Accepted:
                updated = dialog.get_overlay_data()
                if updated:
                    self.text_overlays[index] = updated
                    self.update_text_list()
        elif action == delete_action:
            self.text_overlays.pop(index)
            self.update_text_list()
    
    def update_effect(self, effect: str, value: int):
        """Update effect value"""
        self.effects[effect] = value
        
        # Update label
        if effect == 'brightness':
            self.brightness_label.setText(str(value))
        elif effect == 'contrast':
            self.contrast_label.setText(str(value))
        elif effect == 'saturation':
            self.saturation_label.setText(str(value))
        elif effect == 'vignette':
            self.vignette_label.setText(str(value))
    
    def reset_effects(self):
        """Reset all effects to default"""
        self.brightness_slider.setValue(0)
        self.contrast_slider.setValue(0)
        self.saturation_slider.setValue(0)
        self.vignette_slider.setValue(0)
        
        for key in self.effects:
            self.effects[key] = 0
        
        logger.info("Reset all effects")
    
    def preview_changes(self):
        """Preview changes (restart video with current settings)"""
        if self.vlc_player:
            self.vlc_player.stop()
            self.vlc_player.play()
            self.is_playing = True
            self.play_pause_btn.setText("â¸ï¸ Pause")
            
            QMessageBox.information(
                self, "Preview",
                "Video restarted with current settings.\n\n"
                "Note: Effects and text overlays will be applied during export."
            )
    
    def export_video(self):
        """Export edited video with ffmpeg"""
        if not shutil.which('ffmpeg'):
            QMessageBox.critical(
                self, "ffmpeg Required",
                "ffmpeg is required for video export.\n\n"
                "Please install ffmpeg from:\nhttps://ffmpeg.org/download.html"
            )
            return
        
        # Pause playback
        if self.is_playing:
            self.toggle_playback()
        
        # Generate output filename
        base_name = os.path.splitext(self.video_path)[0]
        output_path = f"{base_name}_edited.mp4"
        
        # Confirm export
        reply = QMessageBox.question(
            self, "Export Video",
            f"Export edited video?\n\nOutput: {os.path.basename(output_path)}\n\n"
            f"Trim: {self.format_time(self.trim_start)} - {self.format_time(self.trim_end)}\n"
            f"Text overlays: {len(self.text_overlays)}\n"
            f"Effects applied: {sum(1 for v in self.effects.values() if v != 0)}",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
        
        # Create progress dialog
        progress = QProgressDialog("Exporting video...", None, 0, 0, self)
        progress.setWindowTitle("Processing")
        progress.setWindowModality(Qt.WindowModal)
        progress.setStyleSheet("""
            QProgressDialog {
                background-color: #2a2a3e;
                color: #f8fafc;
            }
        """)
        progress.show()
        QApplication.processEvents()
        
        try:
            # Build ffmpeg command
            cmd = ['ffmpeg', '-i', self.video_path]
            
            # Trim
            if self.trim_start > 0:
                cmd.extend(['-ss', str(self.trim_start)])
            if self.trim_end < self.video_duration:
                duration = self.trim_end - self.trim_start
                cmd.extend(['-t', str(duration)])
            
            # Video filters
            filters = []
            
            # Crop if specified
            if self.crop_data:
                filters.append(f"crop={self.crop_data['width']}:{self.crop_data['height']}:{self.crop_data['x']}:{self.crop_data['y']}")
            
            # Effects
            if self.effects['brightness'] != 0:
                brightness_val = 1.0 + (self.effects['brightness'] / 100.0)
                filters.append(f"eq=brightness={brightness_val}")
            
            if self.effects['contrast'] != 0:
                contrast_val = 1.0 + (self.effects['contrast'] / 100.0)
                filters.append(f"eq=contrast={contrast_val}")
            
            if self.effects['saturation'] != 0:
                saturation_val = 1.0 + (self.effects['saturation'] / 100.0)
                filters.append(f"eq=saturation={saturation_val}")
            
            if self.effects['vignette'] > 0:
                vignette_val = self.effects['vignette'] / 100.0
                filters.append(f"vignette=angle=PI/4:mode=forward:eval=frame:dither=1:aspect={vignette_val}")
            
            # Text overlays
            for overlay in self.text_overlays:
                # Escape special characters in text
                text = overlay['text'].replace("'", "\\'").replace(":", "\\:")
                font_file = overlay.get('font', 'Arial')
                font_size = overlay.get('size', 48)
                color = overlay.get('color', 'white')
                x = overlay.get('x', 'center')
                y = overlay.get('y', 'center')
                
                # Position mapping
                if x == 'left':
                    x_pos = '10'
                elif x == 'right':
                    x_pos = 'w-tw-10'
                elif x == 'center':
                    x_pos = '(w-tw)/2'
                else:
                    x_pos = str(x)
                
                if y == 'top':
                    y_pos = '10'
                elif y == 'bottom':
                    y_pos = 'h-th-10'
                elif y == 'center':
                    y_pos = '(h-th)/2'
                else:
                    y_pos = str(y)
                
                # Time range
                start = overlay['start']
                end = overlay['end']
                
                drawtext = f"drawtext=text='{text}':fontfile={font_file}:fontsize={font_size}:fontcolor={color}:x={x_pos}:y={y_pos}:enable='between(t,{start},{end})'"
                filters.append(drawtext)
            
            # Apply filters
            if filters:
                cmd.extend(['-vf', ','.join(filters)])
            
            # Output settings
            cmd.extend([
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '192k',
                '-y',
                output_path
            ])
            
            logger.info(f"Export command: {' '.join(cmd)}")
            progress.setLabelText("Processing video with ffmpeg...\nThis may take several minutes.")
            QApplication.processEvents()
            
            # Run ffmpeg
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,  # 10 minute timeout
                creationflags=CREATE_NO_WINDOW if platform.system() == "Windows" else 0
            )
            
            progress.close()
            
            if result.returncode == 0 and os.path.exists(output_path):
                self.edited_video_path = output_path
                
                QMessageBox.information(
                    self, "Success",
                    f"Video exported successfully!\n\n"
                    f"Saved to:\n{output_path}\n\n"
                    f"File size: {os.path.getsize(output_path) / (1024*1024):.2f} MB"
                )
                
                logger.info(f"âœ… Video exported: {output_path}")
                self.accept()
            else:
                error_msg = result.stderr if result.stderr else "Unknown error"
                QMessageBox.critical(
                    self, "Export Failed",
                    f"Failed to export video:\n\n{error_msg[:500]}"
                )
                logger.error(f"Export failed: {error_msg}")
        
        except subprocess.TimeoutExpired:
            progress.close()
            QMessageBox.critical(
                self, "Timeout",
                "Video export took too long and was cancelled.\n\n"
                "Try reducing video length or effects."
            )
        
        except Exception as e:
            progress.close()
            QMessageBox.critical(
                self, "Error",
                f"Export error:\n\n{str(e)}"
            )
            logger.error(f"Export error: {e}")
            logger.error(traceback.format_exc())
    
    def get_edited_video_path(self) -> Optional[str]:
        """Get path to edited video"""
        return self.edited_video_path
    
    def closeEvent(self, event):
        """Clean up on close"""
        self.update_timer.stop()
        
        if self.vlc_player:
            try:
                self.vlc_player.stop()
                self.vlc_player.release()
            except:
                pass
        
        if self.vlc_instance:
            try:
                self.vlc_instance.release()
            except:
                pass
        
        event.accept()


class TextOverlayDialog(QDialog):
    """Dialog for adding/editing text overlays"""
    
    def __init__(self, video_duration: float, parent=None, existing_overlay: Optional[Dict] = None):
        super().__init__(parent)
        self.video_duration = video_duration
        self.existing_overlay = existing_overlay
        
        self.setWindowTitle("âœï¸ Text Overlay")
        self.setMinimumSize(600, 500)
        self.setModal(True)
        
        self.init_ui()
        
        if existing_overlay:
            self.load_overlay(existing_overlay)
    
    def init_ui(self):
        """Initialize UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Title
        title = QLabel("âœï¸ Add Text Overlay")
        title.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #6366f1;
                padding: 10px;
            }
        """)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Text input
        text_group = QGroupBox("✏️ Text Content")
        text_group.setStyleSheet(self.get_groupbox_style())
        text_layout = QVBoxLayout(text_group)
        
        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("Enter your text here...")
        self.text_input.setMaximumHeight(100)
        self.text_input.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 10px;
                color: #f8fafc;
                font-size: 14px;
            }
        """)
        text_layout.addWidget(self.text_input)
        layout.addWidget(text_group)
        
        # Font settings
        font_group = QGroupBox("🕸️ Font Settings")
        font_group.setStyleSheet(self.get_groupbox_style())
        font_layout = QGridLayout(font_group)
        
        font_layout.addWidget(QLabel("Font:"), 0, 0)
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(QFont("Arial"))
        self.font_combo.setStyleSheet("""
            QFontComboBox {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        font_layout.addWidget(self.font_combo, 0, 1, 1, 2)
        
        font_layout.addWidget(QLabel("Size:"), 1, 0)
        self.size_spin = QSpinBox()
        self.size_spin.setRange(12, 200)
        self.size_spin.setValue(48)
        self.size_spin.setSuffix(" px")
        self.size_spin.setStyleSheet(self.get_spinbox_style())
        font_layout.addWidget(self.size_spin, 1, 1)
        
        font_layout.addWidget(QLabel("Color:"), 1, 2)
        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(60, 30)
        self.current_color = QColor(255, 255, 255)
        self.color_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.current_color.name()};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        self.color_btn.clicked.connect(self.choose_color)
        font_layout.addWidget(self.color_btn, 1, 3)
        
        layout.addWidget(font_group)
        
        # Position settings
        position_group = QGroupBox("📍 Position")
        position_group.setStyleSheet(self.get_groupbox_style())
        position_layout = QGridLayout(position_group)
        
        position_layout.addWidget(QLabel("Horizontal:"), 0, 0)
        self.h_position = QComboBox()
        self.h_position.addItems(["Left", "Center", "Right"])
        self.h_position.setCurrentText("Center")
        self.h_position.setStyleSheet("""
            QComboBox {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        position_layout.addWidget(self.h_position, 0, 1)
        
        position_layout.addWidget(QLabel("Vertical:"), 1, 0)
        self.v_position = QComboBox()
        self.v_position.addItems(["Top", "Center", "Bottom"])
        self.v_position.setCurrentText("Bottom")
        self.v_position.setStyleSheet("""
            QComboBox {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        position_layout.addWidget(self.v_position, 1, 1)
        
        # Quick position buttons
        quick_pos_label = QLabel("Quick Position:")
        quick_pos_label.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        position_layout.addWidget(quick_pos_label, 2, 0)
        
        quick_layout = QHBoxLayout()
        positions = [
            ("↖️", "Left", "Top"),
            ("⬆️", "Center", "Top"),
            ("↗️", "Right", "Top"),
            ("⬅️", "Left", "Center"),
            ("⏺️", "Center", "Center"),
            ("➡️", "Right", "Center"),
            ("↙️", "Left", "Bottom"),
            ("⬇️", "Center", "Bottom"),
            ("↘️", "Right", "Bottom"),
      ]  
        
        for icon, h, v in positions:
            btn = QPushButton(icon)
            btn.setFixedSize(40, 40)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #3f3f55;
                    color: #f8fafc;
                    border: 1px solid #6366f1;
                    border-radius: 6px;
                    font-size: 16px;
                }
                QPushButton:hover {
                    background-color: #6366f1;
                }
            """)
            btn.clicked.connect(lambda checked, h=h, v=v: self.set_position(h, v))
            quick_layout.addWidget(btn)
        
        position_layout.addLayout(quick_layout, 2, 1, 1, 2)
        
        layout.addWidget(position_group)
        
        # Timing settings
        timing_group = QGroupBox("⏱️ Timing")
        timing_group.setStyleSheet(self.get_groupbox_style())
        timing_layout = QGridLayout(timing_group)
        
        timing_layout.addWidget(QLabel("Start Time:"), 0, 0)
        self.start_spin = QDoubleSpinBox()
        self.start_spin.setRange(0, self.video_duration)
        self.start_spin.setValue(0)
        self.start_spin.setSingleStep(0.1)
        self.start_spin.setSuffix(" s")
        self.start_spin.setStyleSheet(self.get_spinbox_style())
        timing_layout.addWidget(self.start_spin, 0, 1)
        
        timing_layout.addWidget(QLabel("End Time:"), 0, 2)
        self.end_spin = QDoubleSpinBox()
        self.end_spin.setRange(0, self.video_duration)
        self.end_spin.setValue(self.video_duration)
        self.end_spin.setSingleStep(0.1)
        self.end_spin.setSuffix(" s")
        self.end_spin.setStyleSheet(self.get_spinbox_style())
        timing_layout.addWidget(self.end_spin, 0, 3)
        
        # Quick timing buttons
        full_duration_btn = QPushButton("Full Duration")
        full_duration_btn.clicked.connect(lambda: self.set_timing(0, self.video_duration))
        full_duration_btn.setStyleSheet("""
            QPushButton {
                background-color: #3f3f55;
                color: #f8fafc;
                border: 1px solid #6366f1;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #6366f1;
            }
        """)
        timing_layout.addWidget(full_duration_btn, 1, 0, 1, 2)
        
        first_half_btn = QPushButton("First Half")
        first_half_btn.clicked.connect(lambda: self.set_timing(0, self.video_duration/2))
        first_half_btn.setStyleSheet("""
            QPushButton {
                background-color: #3f3f55;
                color: #f8fafc;
                border: 1px solid #6366f1;
                border-radius: 6px;
                padding: 6px 12px;
            }
            QPushButton:hover {
                background-color: #6366f1;
            }
        """)
        timing_layout.addWidget(first_half_btn, 1, 2, 1, 2)
        
        layout.addWidget(timing_group)
        
        # Preview
        preview_label = QLabel("⏱️ Preview")
        preview_label.setStyleSheet("color: #cbd5e1; font-weight: bold;")
        layout.addWidget(preview_label)
        
        self.preview_label = QLabel()
        self.preview_label.setFixedHeight(80)
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setStyleSheet("""
            QLabel {
                background-color: #000000;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                color: white;
            }
        """)
        layout.addWidget(self.preview_label)
        
        # Connect signals for live preview
        self.text_input.textChanged.connect(self.update_preview)
        self.font_combo.currentFontChanged.connect(self.update_preview)
        self.size_spin.valueChanged.connect(self.update_preview)
        
        self.update_preview()
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        ok_btn = QPushButton("âœ… Add Text")
        ok_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #10b981, stop:1 #059669);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #10b981;
            }
        """)
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        
        cancel_btn = QPushButton("âœ– Cancel")
        cancel_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ef4444, stop:1 #dc2626);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #ef4444;
            }
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
        
        # Style
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
            }
            QLabel {
                color: #f8fafc;
            }
        """)
    
    def get_groupbox_style(self) -> str:
        """Get styled groupbox CSS"""
        return """
            QGroupBox {
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 12px;
                margin-top: 10px;
                padding: 15px;
                font-weight: bold;
                color: #f8fafc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 5px;
                color: #6366f1;
            }
        """
    
    def get_spinbox_style(self) -> str:
        """Get styled spinbox CSS"""
        return """
            QSpinBox, QDoubleSpinBox {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """
    
    def choose_color(self):
        """Choose text color"""
        color = QColorDialog.getColor(self.current_color, self, "Choose Text Color")
        if color.isValid():
            self.current_color = color
            self.color_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color.name()};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
            self.update_preview()
    
    def set_position(self, h: str, v: str):
        """Set position from quick buttons"""
        self.h_position.setCurrentText(h)
        self.v_position.setCurrentText(v)
    
    def set_timing(self, start: float, end: float):
        """Set timing from quick buttons"""
        self.start_spin.setValue(start)
        self.end_spin.setValue(end)
    
    def update_preview(self):
        """Update text preview"""
        text = self.text_input.toPlainText() or "Preview Text"
        font = self.font_combo.currentFont()
        font.setPointSize(max(12, self.size_spin.value() // 4))  # Scale down for preview
        
        self.preview_label.setFont(font)
        self.preview_label.setText(text)
        self.preview_label.setStyleSheet(f"""
            QLabel {{
                background-color: #000000;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                color: {self.current_color.name()};
            }}
        """)
    
    def load_overlay(self, overlay: Dict):
        """Load existing overlay data"""
        self.text_input.setPlainText(overlay.get('text', ''))
        
        font_name = overlay.get('font', 'Arial')
        self.font_combo.setCurrentFont(QFont(font_name))
        
        self.size_spin.setValue(overlay.get('size', 48))
        
        color_str = overlay.get('color', 'white')
        if color_str.startswith('#'):
            self.current_color = QColor(color_str)
        else:
            self.current_color = QColor(color_str)
        self.color_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.current_color.name()};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        
        h_pos = overlay.get('x', 'center')
        if isinstance(h_pos, str):
            self.h_position.setCurrentText(h_pos.capitalize())
        
        v_pos = overlay.get('y', 'bottom')
        if isinstance(v_pos, str):
            self.v_position.setCurrentText(v_pos.capitalize())
        
        self.start_spin.setValue(overlay.get('start', 0))
        self.end_spin.setValue(overlay.get('end', self.video_duration))
        
        self.update_preview()
    
    def get_overlay_data(self) -> Optional[Dict]:
        """Get overlay data"""
        text = self.text_input.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Warning", "Please enter some text")
            return None
        
        return {
            'text': text,
            'font': self.font_combo.currentFont().family(),
            'size': self.size_spin.value(),
            'color': self.current_color.name(),
            'x': self.h_position.currentText().lower(),
            'y': self.v_position.currentText().lower(),
            'start': self.start_spin.value(),
            'end': self.end_spin.value()
        }


class ImageCropperDialog(QDialog):    
    def toggle_video_playback(self):
        """Toggle video playback in preview"""
        if not self.is_video:
            return
        
        if not self.preview_dialog or not self.preview_dialog.isVisible():
            # Create video player popup
            self.show_video_preview()
        else:
            # Close existing preview
            if self.preview_dialog:
                self.preview_dialog.close()
    
    def open_video_editor(self):
        """Open advanced video editor"""
        if not self.is_video or not self.image_path:
            return
        
        try:
            editor = VideoEditorDialog(self.image_path, self.crop_data, self)
            if editor.exec_() == QDialog.Accepted:
                # Get the edited video path
                edited_video = editor.get_edited_video_path()
                if edited_video and os.path.exists(edited_video):
                    # Update to use edited video
                    self.image_path = edited_video
                    self.is_video = True
                    self.load_image()  # Reload with new video
                    QMessageBox.information(
                        self, "Success",
                        f"Video edited successfully!\n\nSaved to:\n{edited_video}"
                    )
        except Exception as e:
            logger.error(f"Video editor error: {e}")
            QMessageBox.critical(self, "Editor Error", f"Failed to open video editor:\n{e}")





class ImageCropperDialog(QDialog):
    """Advanced image/GIF/VIDEO cropper with play button for video preview"""
    
    def __init__(self, image_path: str, parent=None):
        super().__init__(parent)
        self.image_path = image_path
        self.is_gif = image_path.lower().endswith('.gif')
        self.is_video = image_path.lower().endswith(('.mp4', '.avi', '.mov', '.mkv'))
        self.crop_rect = None
        self.original_pixmap = None
        self.movie = None
        self.current_frame = None
        
        # Video playback widgets
        self.video_widget = None
        self.media_player = None
        self.is_playing = False
        self.preview_dialog = None  # Track preview dialog
        
        # Determine media type for title
        if self.is_video:
            media_type = "Video"
        elif self.is_gif:
            media_type = "GIF"
        else:
            media_type = "Image"
        
        self.setWindowTitle(f"Crop {media_type} for Splash Screen")
        self.setMinimumSize(900, 700)
        self.setModal(True)
        
        self.init_ui()
        self.load_image()
    
    def init_ui(self):
        """Initialize cropper UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Dynamic title based on media type
        if self.is_video:
            title_text = "🎥 Crop Video Frame"
            info_text = "Select the area to display in splash screen • Use Play button to preview full video"
        elif self.is_gif:
            title_text = "🎬 Crop Animated GIF"
            info_text = "Select the area to display in splash screen (customizable size in settings)"
        else:
            title_text = "🖼️ Crop Image"
            info_text = "Select the area to display in splash screen (customizable size in settings)"
        
        title = QLabel(title_text)
        title.setStyleSheet("""
            QLabel {
                font-size: 18px;
                font-weight: bold;
                color: #6366f1;
                padding: 10px;
            }
        """)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # Info label
        info = QLabel(info_text)
        info.setStyleSheet("color: #cbd5e1; font-size: 12px;")
        info.setAlignment(Qt.AlignCenter)
        layout.addWidget(info)
        
        # Graphics view for cropping
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setMinimumSize(800, 500)
        self.view.setStyleSheet("""
            QGraphicsView {
                background-color: #1e1e2e;
                border: 2px solid #6366f1;
                border-radius: 12px;
            }
        """)
        layout.addWidget(self.view)
        
        # Crop info
        self.crop_info = QLabel("Click and drag to select crop area")
        self.crop_info.setStyleSheet("""
            QLabel {
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 10px;
                color: #f8fafc;
                font-weight: bold;
            }
        """)
        self.crop_info.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.crop_info)
        
        # Controls
        controls_layout = QHBoxLayout()
        
        # Preset buttons
        preset_group = QGroupBox("Quick Presets")
        preset_group.setStyleSheet(self.get_groupbox_style())
        preset_layout = QHBoxLayout(preset_group)
        
        center_btn = ModernButton("🎯 Center")
        center_btn.clicked.connect(lambda: self.apply_preset("center"))
        preset_layout.addWidget(center_btn)
        
        top_btn = ModernButton("⬆️ Top")
        top_btn.clicked.connect(lambda: self.apply_preset("top"))
        preset_layout.addWidget(top_btn)
        
        bottom_btn = ModernButton("⬇️ Bottom")
        bottom_btn.clicked.connect(lambda: self.apply_preset("bottom"))
        preset_layout.addWidget(bottom_btn)
        
        left_btn = ModernButton("⬅️ Left")
        left_btn.clicked.connect(lambda: self.apply_preset("left"))
        preset_layout.addWidget(left_btn)
        
        right_btn = ModernButton("➡️ Right")
        right_btn.clicked.connect(lambda: self.apply_preset("right"))
        preset_layout.addWidget(right_btn)
        
        controls_layout.addWidget(preset_group)
        layout.addLayout(controls_layout)
        
        # Action buttons
        btn_layout = QHBoxLayout()
        
        reset_btn = ModernButton("🔄 Reset")
        reset_btn.clicked.connect(self.reset_crop)
        btn_layout.addWidget(reset_btn)
        
        # ✅ NEW: Play button for videos
        if self.is_video:
            self.play_btn = ModernButton("▶️ Play Video")
            self.play_btn.clicked.connect(self.toggle_video_playback)
            btn_layout.addWidget(self.play_btn)
        
        preview_btn = ModernButton("👁️ Preview")
        preview_btn.clicked.connect(self.preview_crop)
        btn_layout.addWidget(preview_btn)
        
        self.save_btn = ModernButton("✅ Apply Crop")
        self.save_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.save_btn)
        
        cancel_btn = ModernButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        
        layout.addLayout(btn_layout)
        
        # Style dialog
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
            }
            QLabel {
                color: #f8fafc;
            }
        """)
        
        # Initialize cropping
        self.rubber_band = None
        self.origin = QPoint()
        self.view.viewport().installEventFilter(self)
    
    def get_groupbox_style(self) -> str:
        """Get styled groupbox CSS"""
        return """
            QGroupBox {
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 12px;
                margin-top: 10px;
                padding: 15px;
                font-weight: bold;
                color: #f8fafc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 5px;
                color: #6366f1;
            }
        """
    
    def toggle_video_playback(self):
        """Toggle video playback in preview"""
        if not self.is_video:
            return
        
        if not self.preview_dialog or not self.preview_dialog.isVisible():
            # Create video player popup
            self.show_video_preview()
        else:
            # Close existing preview
            if self.preview_dialog:
                self.preview_dialog.close()
    
    def show_video_preview(self):
        """Show video preview in popup dialog with VLC"""
        # ✅ Check if video needs conversion
        compatible_video = self.check_and_convert_video(self.image_path)
        
        if not compatible_video:
            QMessageBox.critical(
                self, "Playback Error",
                "Could not prepare video for playback.\n\n"
                "The video codec may not be supported.\n"
                "Please try converting the video to H.264/AAC format."
            )
            return
        
        # Create preview dialog
        self.preview_dialog = QDialog(self)
        self.preview_dialog.setWindowTitle("Video Preview")
        self.preview_dialog.setMinimumSize(640, 480)
        self.preview_dialog.setStyleSheet("QDialog { background-color: #1e1e2e; }")
        
        layout = QVBoxLayout(self.preview_dialog)
        
        # ==================== VLC VIDEO WIDGET ====================
        try:
            import vlc
            import sys

            # Create VLC instance
            vlc_args = [
                '--no-xlib',
                '--quiet',
                '--no-video-title-show',
            ]
            
            self.vlc_instance = vlc.Instance(' '.join(vlc_args))
            self.vlc_player = self.vlc_instance.media_player_new()
            
            # Create video widget (platform-specific)
            self.vlc_widget = QFrame()
            self.vlc_widget.setMinimumSize(640, 360)
            self.vlc_widget.setStyleSheet("""
                QFrame {
                    background-color: #000000;
                    border: 2px solid #6366f1;
                    border-radius: 8px;
                }
            """)
            layout.addWidget(self.vlc_widget)
            
            QApplication.processEvents()

            system_name = platform.system()
            if system_name == "Windows":
                self.vlc_player.set_hwnd(int(self.vlc_widget.winId()))
            elif system_name == "Darwin":  # macOS
                self.vlc_player.set_nsobject(int(self.vlc_widget.winId()))
            else:  # Linux
                self.vlc_player.set_xwindow(int(self.vlc_widget.winId()))
            
            # Load media
            media = self.vlc_instance.media_new(compatible_video)
            self.vlc_player.set_media(media)
            self.vlc_player.audio_set_volume(80)
            
            # ==================== CONTROLS ====================
            controls = QHBoxLayout()
            
            # Play/Pause button
            self.play_pause_btn = ModernButton("⏸️ Pause")
            def toggle_play():
                if self.vlc_player and self.vlc_player.is_playing():
                    self.vlc_player.pause()
                    self.play_pause_btn.setText("▶️ Play")
                elif self.vlc_player:
                    self.vlc_player.play()
                    self.play_pause_btn.setText("⏸️ Pause")
            self.play_pause_btn.clicked.connect(toggle_play)
            controls.addWidget(self.play_pause_btn)
            
            # Stop button
            stop_btn = ModernButton("⏹️ Stop")
            stop_btn.clicked.connect(lambda: self.vlc_player.stop() if self.vlc_player else None)
            controls.addWidget(stop_btn)
            
            # Volume slider
            volume_label = QLabel("🔊")
            volume_label.setStyleSheet("color: #f8fafc; font-size: 16px;")
            controls.addWidget(volume_label)
            
            volume_slider = QSlider(Qt.Horizontal)
            volume_slider.setRange(0, 100)
            volume_slider.setValue(80)
            volume_slider.setMaximumWidth(150)
            volume_slider.setStyleSheet("""
                QSlider::groove:horizontal {
                    border: none;
                    height: 6px;
                    background: #3f3f55;
                    border-radius: 3px;
                }
                QSlider::handle:horizontal {
                    background: #6366f1;
                    border: none;
                    width: 14px;
                    height: 14px;
                    margin: -4px 0;
                    border-radius: 7px;
                }
            """)
            volume_slider.valueChanged.connect(
                lambda val: self.vlc_player.audio_set_volume(val) if self.vlc_player else None
            )
            controls.addWidget(volume_slider)
            
            controls.addStretch()
            
            # Close button
            close_btn = ModernButton("✖ Close")
            close_btn.clicked.connect(self.preview_dialog.close)
            controls.addWidget(close_btn)
            
            layout.addLayout(controls)
            
            # ==================== LOOPING ====================
            event_manager = self.vlc_player.event_manager()
            event_manager.event_attach(vlc.EventType.MediaPlayerEndReached, self.on_preview_vlc_end)
            
            # ==================== START PLAYBACK ====================
            QTimer.singleShot(200, self.vlc_player.play)
            self.is_playing = True
            
            # Connect close event
            self.preview_dialog.finished.connect(self.cleanup_preview)
            
            # Show dialog
            self.preview_dialog.show()
            
            logger.info("✅ VLC video preview initialized")
        
        except ImportError:
            QMessageBox.critical(
                self, "VLC Required",
                "VLC is required for video playback.\n\n"
                "Install with:\npip install python-vlc\n\n"
                "And make sure VLC media player is installed on your system."
            )
            logger.error("VLC not installed!")
        
        except Exception as e:
            QMessageBox.critical(
                self, "Video Preview Error",
                f"Failed to initialize video preview:\n\n{str(e)}"
            )
            logger.error(f"VLC preview error: {e}")
            logger.error(traceback.format_exc())


            
    def on_preview_vlc_end(self, event):
        """Handle VLC end of media - loop video"""
        if self.vlc_player:
            self.vlc_player.stop()
            QTimer.singleShot(50, self.vlc_player.play)
    
    def cleanup_preview(self):
        """Clean up VLC resources"""
        if self.vlc_player:
            try:
                self.vlc_player.stop()
                self.vlc_player.release()
                self.vlc_player = None
            except:
                pass
        
        if self.vlc_instance:
            try:
                self.vlc_instance.release()
                self.vlc_instance = None
            except:
                pass
        
        if hasattr(self, 'vlc_widget'):
            try:
                self.vlc_widget.deleteLater()
                self.vlc_widget = None
            except:
                pass
        
        self.preview_dialog = None
        self.play_btn.setText("▶️ Play Video")
        self.is_playing = False
    
    def on_preview_video_status(self, status):
        """Handle video status for looping in preview"""
        if status == QMediaPlayer.EndOfMedia and self.media_player:
            self.media_player.setPosition(0)
            self.media_player.play()
    
    def cleanup_preview(self):
        """Clean up video preview resources"""
        if self.media_player:
            try:
                self.media_player.stop()
                self.media_player.deleteLater()
                self.media_player = None
            except:
                pass
        
        if self.video_widget:
            try:
                self.video_widget.deleteLater()
                self.video_widget = None
            except:
                pass
        
        self.preview_dialog = None
        self.play_btn.setText("▶️ Play Video")
        self.is_playing = False
    
    def check_and_convert_video(self, video_path: str) -> str:
        """Check if video is compatible, convert if needed"""
        if not os.path.exists(video_path):
            return None
        
        # Check if ffmpeg is available
        if not shutil.which('ffmpeg'):
            local_ffmpeg = os.path.join(SCRIPT_DIR, "ffmpeg", "ffmpeg.exe")
            if not os.path.exists(local_ffmpeg):
                return video_path  # Try anyway
        
        # Check cache folder
        cache_dir = os.path.join(SCRIPT_DIR, "video_cache")
        os.makedirs(cache_dir, exist_ok=True)
        
        # Generate cache filename
        import hashlib
        file_hash = hashlib.md5(video_path.encode()).hexdigest()[:12]
        cached_video = os.path.join(cache_dir, f"preview_{file_hash}.mp4")
        
        # Return cached if exists
        if os.path.exists(cached_video):
            return cached_video
        
        # Check if video needs conversion
        try:
            cmd = [
                'ffprobe', '-v', 'error',
                '-select_streams', 'v:0',
                '-show_entries', 'stream=codec_name',
                '-of', 'default=noprint_wrappers=1:nokey=1',
                video_path
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=CREATE_NO_WINDOW if platform.system() == "Windows" else 0
            )
            
            codec = result.stdout.strip().lower()
            
            # Compatible codecs
            if codec in ['h264', 'avc', 'avc1', 'mpeg4']:
                return video_path
            
            # Need conversion - show progress dialog
            progress = QProgressDialog("Converting video for preview...", None, 0, 0, self)
            progress.setWindowTitle("Please Wait")
            progress.setWindowModality(Qt.WindowModal)
            progress.show()
            QApplication.processEvents()
            
            # Convert video
            convert_cmd = [
                'ffmpeg', '-i', video_path,
                '-c:v', 'libx264',
                '-preset', 'ultrafast',
                '-crf', '28',
                '-c:a', 'aac',
                '-b:a', '128k',
                '-y',
                cached_video
            ]
            
            convert_result = subprocess.run(
                convert_cmd,
                capture_output=True,
                timeout=30,
                creationflags=CREATE_NO_WINDOW if platform.system() == "Windows" else 0
            )
            
            progress.close()
            
            if convert_result.returncode == 0 and os.path.exists(cached_video):
                return cached_video
            else:
                return video_path  # Try original anyway
        
        except Exception as e:
            logger.error(f"Video check/conversion error: {e}")
            return video_path  # Try original anyway
    
    def load_image(self):
        """Load image or GIF or VIDEO with proper frame preservation"""
        try:
            # Check if it's a video file
            if self.image_path.lower().endswith(('.mp4', '.avi', '.mov', '.mkv')):
                self.is_video = True
                self.is_gif = False
                
                # Extract first frame using ffmpeg
                try:
                    import subprocess
                    temp_frame = os.path.join(SCRIPT_DIR, "temp_video_frame.jpg")
                    
                    # Use ffmpeg to extract first frame
                    cmd = [
                        'ffmpeg', '-i', self.image_path,
                        '-vframes', '1', '-q:v', '2',
                        '-y', temp_frame
                    ]
                    
                    result = subprocess.run(
                        cmd, 
                        capture_output=True, 
                        timeout=10, 
                        creationflags=CREATE_NO_WINDOW if platform.system() == "Windows" else 0
                    )
                    
                    if os.path.exists(temp_frame) and os.path.getsize(temp_frame) > 0:
                        self.original_pixmap = QPixmap(temp_frame)
                        
                        # Clean up temp file
                        try:
                            os.remove(temp_frame)
                        except:
                            pass
                    else:
                        raise Exception("Could not extract video frame")
                    
                except subprocess.TimeoutExpired:
                    raise Exception("Video frame extraction timed out")
                except FileNotFoundError:
                    raise Exception("ffmpeg not found. Install ffmpeg to crop videos:\nhttps://ffmpeg.org/download.html")
                except Exception as e:
                    raise Exception(f"Video frame extraction failed: {str(e)}")
                
                if self.original_pixmap.isNull():
                    raise Exception("Failed to load video frame")
                
                # Continue with normal cropping flow for video frame
                scaled_pixmap = self.original_pixmap.scaled(
                    750, 450,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                
                self.pixmap_item = QGraphicsPixmapItem(scaled_pixmap)
                self.scene.addItem(self.pixmap_item)
                self.scene.setSceneRect(self.pixmap_item.boundingRect())
                
                pixmap_rect = self.pixmap_item.boundingRect()
                crop_width = min(500, pixmap_rect.width())
                crop_height = min(300, pixmap_rect.height())
                x = (pixmap_rect.width() - crop_width) / 2
                y = (pixmap_rect.height() - crop_height) / 2
                
                self.crop_rect = QRectF(x, y, crop_width, crop_height)
                self.draw_crop_rect()
                self.update_crop_info()
                
                logger.info(f"Video frame loaded for cropping: {self.image_path}")
                return
            
            # Original GIF handling
            if self.is_gif:
                self.movie = QMovie(self.image_path)
                if not self.movie.isValid():
                    raise Exception("Invalid GIF file")
                
                self.movie.jumpToFrame(0)
                first_frame = self.movie.currentPixmap()
                if first_frame.isNull():
                    raise Exception("Could not extract first frame from GIF")
                
                self.original_pixmap = QPixmap(first_frame.size())
                self.original_pixmap.fill(Qt.transparent)
                painter = QPainter(self.original_pixmap)
                painter.drawPixmap(0, 0, first_frame)
                painter.end()
                
                self.current_frame = first_frame
                
                scaled_pixmap = self.original_pixmap.scaled(
                    750, 450,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                
                self.pixmap_item = QGraphicsPixmapItem(scaled_pixmap)
                self.scene.addItem(self.pixmap_item)
                self.scene.setSceneRect(self.pixmap_item.boundingRect())
                
                pixmap_rect = self.pixmap_item.boundingRect()
                crop_width = min(500, pixmap_rect.width())
                crop_height = min(300, pixmap_rect.height())
                x = (pixmap_rect.width() - crop_width) / 2
                y = (pixmap_rect.height() - crop_height) / 2
                
                self.crop_rect = QRectF(x, y, crop_width, crop_height)
                self.draw_crop_rect()
                self.update_crop_info()
                
                self.movie.frameChanged.connect(self.update_gif_frame)
                self.movie.start()
                
            else:
                # Original static image handling
                self.original_pixmap = QPixmap(self.image_path)
                
                if self.original_pixmap.isNull():
                    raise Exception("Failed to load image file")
                
                scaled_pixmap = self.original_pixmap.scaled(
                    750, 450,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                
                self.pixmap_item = QGraphicsPixmapItem(scaled_pixmap)
                self.scene.addItem(self.pixmap_item)
                self.scene.setSceneRect(self.pixmap_item.boundingRect())
                
                pixmap_rect = self.pixmap_item.boundingRect()
                crop_width = min(500, pixmap_rect.width())
                crop_height = min(300, pixmap_rect.height())
                x = (pixmap_rect.width() - crop_width) / 2
                y = (pixmap_rect.height() - crop_height) / 2
                
                self.crop_rect = QRectF(x, y, crop_width, crop_height)
                self.draw_crop_rect()
                self.update_crop_info()
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load image:\n{str(e)}")
            logger.error(f"Image load error: {e}")
            self.original_pixmap = None
    
    def update_gif_frame(self):
        """Update GIF frame during animation"""
        if self.movie and self.is_gif:
            self.current_frame = self.movie.currentPixmap()
            if self.current_frame and not self.current_frame.isNull():
                scaled = self.current_frame.scaled(
                    750, 450,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.pixmap_item.setPixmap(scaled)
    
    def draw_crop_rect(self):
        """Draw crop rectangle overlay"""
        if self.crop_rect:
            for item in self.scene.items():
                if isinstance(item, QGraphicsRectItem):
                    self.scene.removeItem(item)
            
            pen = QPen(QColor(99, 102, 241), 3, Qt.DashLine)
            self.crop_rect_item = self.scene.addRect(self.crop_rect, pen)
            
            pixmap_rect = self.pixmap_item.boundingRect()
            
            if self.crop_rect.top() > 0:
                top_rect = QRectF(0, 0, pixmap_rect.width(), self.crop_rect.top())
                self.scene.addRect(top_rect, QPen(Qt.NoPen), QBrush(QColor(0, 0, 0, 150)))
            
            if self.crop_rect.bottom() < pixmap_rect.height():
                bottom_rect = QRectF(
                    0, self.crop_rect.bottom(),
                    pixmap_rect.width(),
                    pixmap_rect.height() - self.crop_rect.bottom()
                )
                self.scene.addRect(bottom_rect, QPen(Qt.NoPen), QBrush(QColor(0, 0, 0, 150)))
            
            if self.crop_rect.left() > 0:
                left_rect = QRectF(
                    0, self.crop_rect.top(),
                    self.crop_rect.left(),
                    self.crop_rect.height()
                )
                self.scene.addRect(left_rect, QPen(Qt.NoPen), QBrush(QColor(0, 0, 0, 150)))
            
            if self.crop_rect.right() < pixmap_rect.width():
                right_rect = QRectF(
                    self.crop_rect.right(), self.crop_rect.top(),
                    pixmap_rect.width() - self.crop_rect.right(),
                    self.crop_rect.height()
                )
                self.scene.addRect(right_rect, QPen(Qt.NoPen), QBrush(QColor(0, 0, 0, 150)))
    
    def eventFilter(self, obj, event):
        """Handle mouse events for cropping"""
        if obj == self.view.viewport():
            if event.type() == event.MouseButtonPress:
                self.origin = self.view.mapToScene(event.pos()).toPoint()
                if not self.rubber_band:
                    self.rubber_band = QRubberBand(QRubberBand.Rectangle, self.view.viewport())
                self.rubber_band.setGeometry(QRect(event.pos(), QSize()))
                self.rubber_band.show()
                return True
            
            elif event.type() == event.MouseMove:
                if self.rubber_band and self.rubber_band.isVisible():
                    self.rubber_band.setGeometry(QRect(
                        self.view.mapFromScene(self.origin),
                        event.pos()
                    ).normalized())
                return True
            
            elif event.type() == event.MouseButtonRelease:
                if self.rubber_band:
                    self.rubber_band.hide()
                    rect = self.rubber_band.geometry()
                    scene_rect = self.view.mapToScene(rect).boundingRect()
                    
                    pixmap_rect = self.pixmap_item.boundingRect()
                    scene_rect = scene_rect.intersected(pixmap_rect)
                    
                    if scene_rect.width() > 50 and scene_rect.height() > 50:
                        self.crop_rect = scene_rect
                        self.draw_crop_rect()
                        self.update_crop_info()
                return True
        
        return super().eventFilter(obj, event)
    
    def apply_preset(self, preset: str):
        """Apply preset crop positions"""
        if not self.pixmap_item:
            return
        
        pixmap_rect = self.pixmap_item.boundingRect()
        crop_width = min(500, pixmap_rect.width())
        crop_height = min(300, pixmap_rect.height())
        
        if preset == "center":
            x = (pixmap_rect.width() - crop_width) / 2
            y = (pixmap_rect.height() - crop_height) / 2
        elif preset == "top":
            x = (pixmap_rect.width() - crop_width) / 2
            y = 0
        elif preset == "bottom":
            x = (pixmap_rect.width() - crop_width) / 2
            y = pixmap_rect.height() - crop_height
        elif preset == "left":
            x = 0
            y = (pixmap_rect.height() - crop_height) / 2
        elif preset == "right":
            x = pixmap_rect.width() - crop_width
            y = (pixmap_rect.height() - crop_height) / 2
        else:
            return
        
        self.crop_rect = QRectF(x, y, crop_width, crop_height)
        self.draw_crop_rect()
        self.update_crop_info()
    
    def update_crop_info(self):
        """Update crop information label"""
        if self.crop_rect:
            self.crop_info.setText(
                f"Crop Area: {int(self.crop_rect.width())}x{int(self.crop_rect.height())} "
                f"at ({int(self.crop_rect.x())}, {int(self.crop_rect.y())})"
            )
    
    def reset_crop(self):
        """Reset to center crop"""
        self.apply_preset("center")
    
    def preview_crop(self):
        """Preview cropped result"""
        if not self.crop_rect or not self.original_pixmap:
            return
        
        scale_x = self.original_pixmap.width() / self.pixmap_item.boundingRect().width()
        scale_y = self.original_pixmap.height() / self.pixmap_item.boundingRect().height()
        
        crop_x = int(self.crop_rect.x() * scale_x)
        crop_y = int(self.crop_rect.y() * scale_y)
        crop_w = int(self.crop_rect.width() * scale_x)
        crop_h = int(self.crop_rect.height() * scale_y)
        
        cropped = self.original_pixmap.copy(crop_x, crop_y, crop_w, crop_h)
        
        preview_dialog = QDialog(self)
        preview_dialog.setWindowTitle("Crop Preview")
        preview_dialog.setStyleSheet("QDialog { background-color: #1e1e2e; }")
        
        layout = QVBoxLayout(preview_dialog)
        
        label = QLabel()
        scaled = cropped.scaled(500, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        label.setPixmap(scaled)
        label.setAlignment(Qt.AlignCenter)
        layout.addWidget(label)
        
        close_btn = ModernButton("Close")
        close_btn.clicked.connect(preview_dialog.accept)
        layout.addWidget(close_btn)
        
        preview_dialog.exec_()
    
    def accept(self):
        """Override accept to properly stop movie and validate data"""
        # Clean up movie
        if self.movie:
            try:
                self.movie.stop()
                try:
                    self.movie.frameChanged.disconnect(self.update_gif_frame)
                except:
                    pass
            except Exception as e:
                logger.warning(f"Error stopping movie: {e}")
        
        # Clean up video player if active
        if self.media_player:
            try:
                self.media_player.stop()
                self.media_player.deleteLater()
            except:
                pass
        
        if self.preview_dialog:
            try:
                self.preview_dialog.close()
            except:
                pass
        
        # Validate data
        if not self.original_pixmap or self.original_pixmap.isNull():
            QMessageBox.warning(
                self, 
                "Invalid Image", 
                "The image data is invalid. Please try loading again."
            )
            return
        
        if not self.crop_rect:
            QMessageBox.warning(
                self, 
                "No Crop Area", 
                "Please select a crop area before continuing."
            )
            return
        
        crop_data = self.get_crop_data()
        if not crop_data:
            QMessageBox.warning(
                self, 
                "Invalid Crop Data", 
                "Could not calculate crop data. Please try again."
            )
            return
        
        super().accept()
    
    def reject(self):
        """Override reject to properly stop movie"""
        if self.movie:
            try:
                self.movie.stop()
                try:
                    self.movie.frameChanged.disconnect(self.update_gif_frame)
                except:
                    pass
            except Exception as e:
                logger.warning(f"Error stopping movie on reject: {e}")
        
        # Stop video player if active
        if self.media_player:
            try:
                self.media_player.stop()
                self.media_player.deleteLater()
            except:
                pass
        
        if self.preview_dialog:
            try:
                self.preview_dialog.close()
            except:
                pass
        
        super().reject()
    
    def get_crop_data(self) -> Dict:
        """Get crop rectangle data in original image coordinates"""
        if not self.crop_rect:
            logger.error("No crop rectangle defined")
            return None
        
        if not self.original_pixmap or self.original_pixmap.isNull():
            logger.error("Original pixmap is null or invalid")
            return None
        
        if not self.pixmap_item:
            logger.error("No pixmap item found")
            return None
        
        try:
            display_rect = self.pixmap_item.boundingRect()
            if display_rect.width() <= 0 or display_rect.height() <= 0:
                logger.error("Invalid display dimensions")
                return None
            
            scale_x = self.original_pixmap.width() / display_rect.width()
            scale_y = self.original_pixmap.height() / display_rect.height()
            
            orig_x = int(self.crop_rect.x() * scale_x)
            orig_y = int(self.crop_rect.y() * scale_y)
            orig_width = int(self.crop_rect.width() * scale_x)
            orig_height = int(self.crop_rect.height() * scale_y)
            
            orig_x = max(0, min(orig_x, self.original_pixmap.width() - 1))
            orig_y = max(0, min(orig_y, self.original_pixmap.height() - 1))
            orig_width = max(1, min(orig_width, self.original_pixmap.width() - orig_x))
            orig_height = max(1, min(orig_height, self.original_pixmap.height() - orig_y))
            
            crop_data = {
                'x': orig_x,
                'y': orig_y,
                'width': orig_width,
                'height': orig_height
            }
            
            logger.info(f"Crop data calculated: {crop_data}")
            return crop_data
            
        except Exception as e:
            logger.error(f"Error calculating crop data: {e}")
            logger.error(traceback.format_exc())
            return None
    
    def closeEvent(self, event):
        """Clean up on close"""
        if self.movie:
            try:
                self.movie.stop()
            except:
                pass
        
        if self.media_player:
            try:
                self.media_player.stop()
                self.media_player.deleteLater()
            except:
                pass
        
        if self.preview_dialog:
            try:
                self.preview_dialog.close()
            except:
                pass
        
        event.accept()
# ==================== MODERN UI COMPONENTS ====================
class ModernProgressBar(QProgressBar):
    """Custom progress bar with modern gradient styling"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextVisible(True)
        self.setMinimum(0)
        self.setMaximum(100)
        self.setValue(0)
        self.accent_color = "#6366f1"
        self.update_style()
    
    def set_accent_color(self, color: str):
        self.accent_color = color
        self.update_style()
    
    def update_style(self):
        self.setStyleSheet(f"""
            QProgressBar {{
                border: none;
                border-radius: 10px;
                background-color: rgba(255, 255, 255, 0.1);
                text-align: center;
                color: #f8fafc;
                font-weight: bold;
                height: 20px;
            }}
            QProgressBar::chunk {{
                border-radius: 10px;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 {self.accent_color},
                    stop:0.5 {self.lighten_color(self.accent_color)},
                    stop:1 {self.lighten_color(self.accent_color, 40)}
                );
            }}
        """)
    
    def lighten_color(self, hex_color: str, amount: int = 20) -> str:
        """Lighten a hex color"""
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        rgb = tuple(min(255, c + amount) for c in rgb)
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

class ModernButton(QPushButton):
    """Modern styled button with hover effects"""
    def __init__(self, text: str, icon_name: str = None, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.accent_color = "#6366f1"
        if icon_name:
            self.setIcon(self.get_icon(icon_name))
            self.setIconSize(QSize(20, 20))
        self.update_style()
        self.add_shadow()
    
    def set_accent_color(self, color: str):
        self.accent_color = color
        self.update_style()
    
    def update_style(self):
        darker = self.darken_color(self.accent_color, 20)
        lighter = self.lighten_color(self.accent_color, 20)
        
        self.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 {self.accent_color},
                    stop:1 {darker}
                );
                color: white;
                border: none;
                border-radius: 12px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 {lighter},
                    stop:1 {self.accent_color}
                );
            }}
            QPushButton:pressed {{
                background: {darker};
            }}
            QPushButton:disabled {{
                background: #64748b;
                color: #94a3b8;
            }}
        """)
    
    def darken_color(self, hex_color: str, amount: int = 20) -> str:
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        rgb = tuple(max(0, c - amount) for c in rgb)
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
    
    def lighten_color(self, hex_color: str, amount: int = 20) -> str:
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        rgb = tuple(min(255, c + amount) for c in rgb)
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
    
    def add_shadow(self):
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(15)
        color = QColor(self.accent_color)
        color.setAlpha(80)
        shadow.setColor(color)
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)
    
    def get_icon(self, name: str) -> QIcon:
        """Create simple colored icon"""
        pixmap = QPixmap(24, 24)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(255, 255, 255))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(4, 4, 16, 16)
        painter.end()
        return QIcon(pixmap)

class ModernLineEdit(QLineEdit):
    """Modern styled line edit with rounded corners"""
    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.accent_color = "#6366f1"
        self.update_style()
    
    def set_accent_color(self, color: str):
        self.accent_color = color
        self.update_style()
    
    def update_style(self):
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 12px;
                padding: 10px 15px;
                color: #f8fafc;
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border: 2px solid {self.accent_color};
                background-color: rgba(255, 255, 255, 0.08);
            }}
        """)

class ModernComboBox(QComboBox):
    """Modern styled combo box"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.accent_color = "#6366f1"
        self.update_style()
    
    def set_accent_color(self, color: str):
        self.accent_color = color
        self.update_style()
    
    def update_style(self):
        self.setStyleSheet(f"""
            QComboBox {{
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 12px;
                padding: 10px 15px;
                color: #f8fafc;
                font-size: 13px;
            }}
            QComboBox:hover {{
                border: 2px solid {self.accent_color};
            }}
            QComboBox::drop-down {{
                border: none;
            }}
            QComboBox QAbstractItemView {{
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                selection-background-color: {self.accent_color};
                color: #f8fafc;
            }}
        """)

class ModernTableWidget(QTableWidget):
    """Modern styled table widget"""
    def __init__(self, rows: int, cols: int, parent=None):
        super().__init__(rows, cols, parent)
        self.accent_color = "#6366f1"
        self.apply_modern_style()
    
    def set_accent_color(self, color: str):
        self.accent_color = color
        self.apply_modern_style()
    
    def apply_modern_style(self):
        self.setStyleSheet(f"""
            QTableWidget {{
                background-color: #1e1e2e;
                border: none;
                border-radius: 12px;
                gridline-color: #3f3f55;
                color: #f8fafc;
            }}
            QTableWidget::item {{
                padding: 10px;
                border-bottom: 1px solid #3f3f55;
            }}
            QTableWidget::item:selected {{
                background-color: rgba({self.hex_to_rgb(self.accent_color)}, 0.3);
            }}
            QHeaderView::section {{
                background-color: #2a2a3e;
                color: #f8fafc;
                padding: 12px;
                border: none;
                border-bottom: 2px solid {self.accent_color};
                font-weight: bold;
            }}
        """)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QTableWidget.SelectRows)
    
    def hex_to_rgb(self, hex_color: str) -> str:
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        return f"{rgb[0]}, {rgb[1]}, {rgb[2]}"
class CustomSplashScreen(QWidget):
    """Enhanced splash screen with VLC video playback - FUCK DIRECTSHOW!"""
    def __init__(self, config: Dict):
        super().__init__()
        self.config = config
        self.bg_image_path = config.get('splash_bg_image')
        self.bg_video_path = config.get('splash_video_path')
        self.bg_color = config.get('splash_bg_color', '#1e1e2e')
        self.gradient_type = config.get('splash_gradient_type', 'linear')
        self.crop_data = config.get('splash_crop_data')
        self.splash_width = config.get('splash_width', 500)
        self.splash_height = config.get('splash_height', 300)
        self.splash_font = config.get('splash_font', 'Segoe UI')
        self.splash_font_size = config.get('splash_font_size', 14)
        self.splash_title_color = config.get('splash_title_color', '#ffffff')
        self.splash_text_color = config.get('splash_text_color', '#cbd5e1')
        self.splash_overlay_enabled = config.get('splash_overlay_enabled', True)
        self.splash_duration = int(config.get('splash_duration', 3) * 1000)

        # Auto-disable overlay if media is set
        if (self.bg_image_path and os.path.exists(self.bg_image_path)) or \
           (self.bg_video_path and os.path.exists(self.bg_video_path)):
            self.splash_overlay_enabled = False

        self.is_gif = self.bg_image_path and self.bg_image_path.lower().endswith('.gif') if self.bg_image_path else False
        self.is_video = self.bg_video_path and self.bg_video_path.lower().endswith(('.mp4', '.avi', '.mov', '.mkv')) if self.bg_video_path else False
        
        # Media widgets
        self.movie = None
        self.gif_label = None
        self.vlc_instance = None
        self.vlc_player = None
        self.vlc_widget = None

        self.setWindowFlags(Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        # Force close timer - closes splash IMMEDIATELY when duration ends
        self.force_close_timer = QTimer(self)
        self.force_close_timer.setSingleShot(True)
        self.force_close_timer.timeout.connect(self.force_close)
        self.force_close_timer.start(self.splash_duration)  # ✅ EXACT DURATION, NO +500ms

        self.setup_ui()

    def setup_ui(self):
        """Initialize splash screen UI with VLC video support"""
        self.setFixedSize(self.splash_width, self.splash_height)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        content = QWidget()
        content.setObjectName("splashContent")
        content_layout = QVBoxLayout(content)
        content_layout.setAlignment(Qt.AlignCenter)
        content_layout.setSpacing(20)

        # ==================== VLC VIDEO PLAYBACK ====================
        if self.is_video and self.bg_video_path and os.path.exists(self.bg_video_path):
            try:
                import vlc
                
                logger.info(f"🎬 Loading video with VLC: {self.bg_video_path}")

                # Create VLC instance with hardware acceleration + AUDIO ENABLED
                vlc_args = [
                    '--no-xlib',
                    '--quiet',
                    '--no-video-title-show',
                    # ✅ AUDIO ENABLED (removed '--no-audio')
                ]
                
                self.vlc_instance = vlc.Instance(' '.join(vlc_args))
                self.vlc_player = self.vlc_instance.media_player_new()

                # Create video widget (platform-specific)
                if platform.system() == "Windows":
                    self.vlc_widget = QFrame()
                    self.vlc_widget.setFixedSize(self.splash_width, self.splash_height)
                    self.vlc_widget.setStyleSheet("QFrame { background-color: #000000; }")
                    
                    # Add to layout FIRST
                    content_layout.addWidget(self.vlc_widget)
                    
                    # Process events to ensure widget is rendered
                    QApplication.processEvents()
                    
                    # Then set hwnd
                    self.vlc_player.set_hwnd(int(self.vlc_widget.winId()))
                else:
                    self.vlc_widget = QFrame()
                    self.vlc_widget.setFixedSize(self.splash_width, self.splash_height)
                    self.vlc_widget.setStyleSheet("QFrame { background-color: #000000; }")
                    
                    content_layout.addWidget(self.vlc_widget)
                    QApplication.processEvents()
                    
                    self.vlc_player.set_xwindow(int(self.vlc_widget.winId()))

                # Load media
                media = self.vlc_instance.media_new(self.bg_video_path)
                
                # ✅ CRITICAL FIX: Apply crop using VLC's correct syntax
                if self.crop_data:
                    x = self.crop_data['x']
                    y = self.crop_data['y']
                    w = self.crop_data['width']
                    h = self.crop_data['height']
                    
                    # VLC crop format: <width>:<height>:<x>:<y>
                    crop_string = f"{w}:{h}:{x}:{y}"
                    media.add_option(f":crop={crop_string}")
                    
                    logger.info(f"📐 Video crop applied: {crop_string}")
                
                self.vlc_player.set_media(media)
                
                # ✅ SET VOLUME TO 100% (full audio)
                self.vlc_player.audio_set_volume(100)

                # ==================== TEXT OVERLAY ====================
                overlay_container = QWidget(self.vlc_widget)
                overlay_container.setAttribute(Qt.WA_TranslucentBackground)
                overlay_container.setGeometry(0, 0, self.splash_width, self.splash_height)
                overlay_container.raise_()

                overlay_layout = QVBoxLayout(overlay_container)
                overlay_layout.setAlignment(Qt.AlignCenter)
                overlay_layout.setContentsMargins(20, 20, 20, 20)

                text_container = QWidget()
                if self.splash_overlay_enabled:
                    text_container.setStyleSheet("""
                        QWidget {
                            background-color: rgba(30, 30, 46, 0.85);
                            border-radius: 15px;
                            padding: 20px;
                        }
                    """)
                else:
                    text_container.setStyleSheet("QWidget { background: transparent; }")
                text_container.setMaximumWidth(int(self.splash_width * 0.8))

                text_layout = QVBoxLayout(text_container)
                text_layout.setSpacing(10)

                # Title
                title = QLabel(f"🎬 {APP_NAME}")
                title.setStyleSheet(f"""
                    color: {self.splash_title_color};
                    font-size: {self.splash_font_size + 14}px;
                    font-weight: bold;
                    background: transparent;
                    font-family: '{self.splash_font}';
                """)
                title.setAlignment(Qt.AlignCenter)
                text_layout.addWidget(title)

                # Version
                version = QLabel(f"Version {VERSION}")
                version.setStyleSheet(f"""
                    color: {self.splash_text_color};
                    font-size: {self.splash_font_size + 2}px;
                    background: transparent;
                    font-family: '{self.splash_font}';
                """)
                version.setAlignment(Qt.AlignCenter)
                text_layout.addWidget(version)

                # Author
                author = QLabel(f"by {AUTHOR}")
                author.setStyleSheet(f"""
                    color: {self.splash_text_color};
                    font-size: {self.splash_font_size}px;
                    font-style: italic;
                    background: transparent;
                    font-family: '{self.splash_font}';
                """)
                author.setAlignment(Qt.AlignCenter)
                text_layout.addWidget(author)

                # Loading
                self.loading_label = QLabel("Loading...")
                self.loading_label.setStyleSheet(f"""
                    color: #6366f1;
                    font-size: {self.splash_font_size}px;
                    font-weight: bold;
                    background: transparent;
                    font-family: '{self.splash_font}';
                """)
                self.loading_label.setAlignment(Qt.AlignCenter)
                text_layout.addWidget(self.loading_label)

                overlay_layout.addStretch()
                overlay_layout.addWidget(text_container)
                overlay_layout.addStretch()

                # ✅ NO LOOPING - Splash plays ONCE then app starts
                # (Removed event_attach for MediaPlayerEndReached)

                # Start playback after short delay
                QTimer.singleShot(100, self.vlc_player.play)

                logger.info("✅ VLC splash initialized (60fps 4K ready, audio enabled)")

            except ImportError:
                logger.error("❌ VLC not installed! Install with: pip install python-vlc")
                QMessageBox.warning(
                    None, "VLC Required",
                    "VLC is required for video playback.\n\n"
                    "Install with:\npip install python-vlc\n\n"
                    "And make sure VLC media player is installed on your system."
                )
                self.use_fallback_background(content)
            except Exception as e:
                logger.error(f"❌ VLC splash error: {e}")
                logger.error(traceback.format_exc())
                self.use_fallback_background(content)

        # ==================== GIF PLAYBACK ====================
        elif self.is_gif and self.bg_image_path and os.path.exists(self.bg_image_path):
            self.gif_label = QLabel()
            self.gif_label.setFixedSize(self.splash_width, self.splash_height)
            self.gif_label.setAlignment(Qt.AlignCenter)
            self.gif_label.setScaledContents(False)
            
            try:
                self.movie = QMovie(self.bg_image_path)
                if self.movie.isValid():
                    if self.crop_data:
                        self.movie.frameChanged.connect(self.update_cropped_gif_frame)
                    else:
                        self.movie.frameChanged.connect(self.update_gif_frame)
                    
                    self.movie.start()
                    self.gif_label.setMovie(self.movie)
                else:
                    logger.error(f"Invalid GIF: {self.bg_image_path}")
                    self.use_fallback_background(content)
            except Exception as e:
                logger.error(f"GIF load error: {e}")
                self.use_fallback_background(content)
            
            while content_layout.count():
                item = content_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            
            content_layout.addWidget(self.gif_label)
            
            # Text overlay for GIF
            overlay_container = QWidget(content)
            overlay_container.setAttribute(Qt.WA_TranslucentBackground)
            overlay_container.setGeometry(0, 0, self.splash_width, self.splash_height)
            overlay_container.raise_()
            
            overlay_layout = QVBoxLayout(overlay_container)
            overlay_layout.setAlignment(Qt.AlignCenter)
            overlay_layout.setContentsMargins(20, 20, 20, 20)
            
            text_container = QWidget()
            if self.splash_overlay_enabled:
                text_container.setStyleSheet("""
                    QWidget {
                        background-color: rgba(30, 30, 46, 0.85);
                        border-radius: 15px;
                        padding: 20px;
                    }
                """)
            else:
                text_container.setStyleSheet("QWidget { background: transparent; }")
            text_container.setMaximumWidth(int(self.splash_width * 0.8))
            
            text_layout = QVBoxLayout(text_container)
            text_layout.setSpacing(10)
            
            title = QLabel(f"🎬 {APP_NAME}")
            title.setStyleSheet(f"""
                color: {self.splash_title_color}; 
                font-size: {self.splash_font_size + 14}px; 
                font-weight: bold; 
                background: transparent; 
                font-family: '{self.splash_font}';
            """)
            title.setAlignment(Qt.AlignCenter)
            text_layout.addWidget(title)
            
            version = QLabel(f"Version {VERSION}")
            version.setStyleSheet(f"""
                color: {self.splash_text_color}; 
                font-size: {self.splash_font_size + 2}px; 
                background: transparent; 
                font-family: '{self.splash_font}';
            """)
            version.setAlignment(Qt.AlignCenter)
            text_layout.addWidget(version)
            
            author = QLabel(f"by {AUTHOR}")
            author.setStyleSheet(f"""
                color: {self.splash_text_color}; 
                font-size: {self.splash_font_size}px; 
                font-style: italic; 
                background: transparent; 
                font-family: '{self.splash_font}';
            """)
            author.setAlignment(Qt.AlignCenter)
            text_layout.addWidget(author)
            
            self.loading_label = QLabel("Loading...")
            self.loading_label.setStyleSheet(f"""
                color: #6366f1; 
                font-size: {self.splash_font_size}px; 
                font-weight: bold; 
                background: transparent; 
                font-family: '{self.splash_font}';
            """)
            self.loading_label.setAlignment(Qt.AlignCenter)
            text_layout.addWidget(self.loading_label)
            
            overlay_layout.addStretch()
            overlay_layout.addWidget(text_container)
            overlay_layout.addStretch()
        
        # ==================== STATIC IMAGE / GRADIENT ====================
        else:
            title = QLabel(f"🎬 {APP_NAME}")
            title.setStyleSheet(f"""
                color: {self.splash_title_color}; 
                font-size: {self.splash_font_size + 14}px; 
                font-weight: bold; 
                font-family: '{self.splash_font}';
            """)
            title.setAlignment(Qt.AlignCenter)
            content_layout.addWidget(title)
            
            version = QLabel(f"Version {VERSION}")
            version.setStyleSheet(f"""
                color: {self.splash_text_color}; 
                font-size: {self.splash_font_size + 2}px; 
                font-family: '{self.splash_font}';
            """)
            version.setAlignment(Qt.AlignCenter)
            content_layout.addWidget(version)
            
            author = QLabel(f"by {AUTHOR}")
            author.setStyleSheet(f"""
                color: {self.splash_text_color}; 
                font-size: {self.splash_font_size}px; 
                font-style: italic; 
                font-family: '{self.splash_font}';
            """)
            author.setAlignment(Qt.AlignCenter)
            content_layout.addWidget(author)
            
            self.loading_label = QLabel("Loading...")
            self.loading_label.setStyleSheet(f"""
                color: #6366f1; 
                font-size: {self.splash_font_size}px; 
                font-weight: bold; 
                font-family: '{self.splash_font}';
            """)
            self.loading_label.setAlignment(Qt.AlignCenter)
            content_layout.addWidget(self.loading_label)
            
            self.progress = QProgressBar()
            self.progress.setRange(0, 0)
            self.progress.setTextVisible(False)
            self.progress.setFixedHeight(4)
            self.progress.setStyleSheet("""
                QProgressBar {
                    border: none;
                    background-color: rgba(255, 255, 255, 0.1);
                    border-radius: 2px;
                }
                QProgressBar::chunk {
                    background-color: #6366f1;
                    border-radius: 2px;
                }
            """)
            content_layout.addWidget(self.progress)
        
        content_layout.addStretch()
        layout.addWidget(content)
        
        self.update_background()

    def update_gif_frame(self):
        """Update GIF frame"""
        if self.movie and self.gif_label:
            current_pixmap = self.movie.currentPixmap()
            if not current_pixmap.isNull():
                scaled = current_pixmap.scaled(
                    self.splash_width, self.splash_height,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.gif_label.setPixmap(scaled)
    
    def update_cropped_gif_frame(self):
        """Update GIF frame with cropping"""
        if self.movie and self.gif_label and self.crop_data:
            current_pixmap = self.movie.currentPixmap()
            if not current_pixmap.isNull():
                cropped = current_pixmap.copy(
                    self.crop_data['x'],
                    self.crop_data['y'],
                    self.crop_data['width'],
                    self.crop_data['height']
                )
                
                scaled = cropped.scaled(
                    self.splash_width, self.splash_height,
                    Qt.KeepAspectRatio,
                    Qt.SmoothTransformation
                )
                self.gif_label.setPixmap(scaled)

    def use_fallback_background(self, content: QWidget):
        """Fallback to gradient"""
        self.is_video = False
        self.is_gif = False
        content_layout = content.layout()
        if content_layout:
            while content_layout.count():
                item = content_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

    def update_background(self):
        """Update background styling"""
        if self.is_gif or self.is_video:
            return
        
        if self.bg_image_path and os.path.exists(self.bg_image_path):
            try:
                image = QPixmap(self.bg_image_path)
                if not image.isNull():
                    if self.crop_data:
                        image = image.copy(
                            self.crop_data['x'],
                            self.crop_data['y'],
                            self.crop_data['width'],
                            self.crop_data['height']
                        )
                    
                    scaled = image.scaled(self.splash_width, self.splash_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    
                    temp_path = os.path.join(SCRIPT_DIR, "temp_splash_bg.png")
                    scaled.save(temp_path)
                    
                    self.setStyleSheet(f"""
                        QWidget {{
                            border-radius: 20px;
                        }}
                        QWidget#splashContent {{
                            background-image: url({temp_path.replace(os.sep, '/')});
                            background-position: center;
                            background-repeat: no-repeat;
                            border-radius: 20px;
                            border: 3px solid #6366f1;
                        }}
                    """)
                    return
            except Exception as e:
                logger.error(f"Image load error: {e}")
        
        if self.gradient_type == "linear":
            gradient = f"""
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 {self.bg_color},
                    stop:1 {self.darken_color(self.bg_color, 30)}
                );
            """
        else:
            gradient = f"""
                background: qradialgradient(
                    cx:0.5, cy:0.5, radius:1,
                    stop:0 {self.bg_color},
                    stop:1 {self.darken_color(self.bg_color, 40)}
                );
            """
        
        self.setStyleSheet(f"""
            QWidget {{
                border-radius: 20px;
            }}
            QWidget#splashContent {{
                {gradient}
                border-radius: 20px;
                border: 3px solid #6366f1;
            }}
        """)
    
    def darken_color(self, hex_color: str, amount: int = 20) -> str:
        hex_color = hex_color.lstrip('#')
        rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        rgb = tuple(max(0, c - amount) for c in rgb)
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"
    
    def update_message(self, message: str):
        """Update loading message"""
        if hasattr(self, 'loading_label'):
            self.loading_label.setText(message)
    
    def force_close(self):
        """Force close splash - IMMEDIATE, NO DELAY"""
        logger.info("🚀 Splash duration ended - starting app NOW!")
        try:
            if self.movie:
                self.movie.stop()
            if self.vlc_player:
                self.vlc_player.stop()
        except:
            pass
        
        # ✅ CRITICAL: Close immediately without any delay
        self.close()
        self.deleteLater()
    
    def closeEvent(self, event):
        """Clean up on close"""
        self.force_close_timer.stop()
        
        if self.movie:
            try:
                self.movie.stop()
                self.movie.frameChanged.disconnect()
            except:
                pass
        
        if self.vlc_player:
            try:
                self.vlc_player.stop()
                self.vlc_player.release()
                self.vlc_player = None
            except:
                pass
        
        if self.vlc_instance:
            try:
                self.vlc_instance.release()
                self.vlc_instance = None
            except:
                pass
        
        event.accept()
        logger.info("✅ Splash screen closed, app starting...")
# ==================== DEPENDENCY MANAGER ====================
class DependencyChecker:
    """Handles dependency checking and installation"""
    def __init__(self):
        self.dependencies = {
            "PyQt5": {"pip": "PyQt5", "version": "5.15.11", "import_name": "PyQt5.QtWidgets"},
            "psutil": {"pip": "psutil", "version": None, "import_name": "psutil"},
            "yt-dlp": {"pip": "yt-dlp", "version": None, "import_name": "yt_dlp"},
            "PyQtWebEngine": {"pip": "PyQtWebEngine", "version": None, "import_name": "PyQt5.QtWebEngineWidgets"},
            "requests": {"pip": "requests", "version": None, "import_name": "requests"},
            "plyer": {"pip": "plyer", "version": None, "import_name": "plyer"},
            "pyvlc": {"pip": "python-vlc", "version": None, "import_name": "vlc"},
            "ffmpeg": {"pip": None, "version": None, "import_name": None}
        }
        self.python_exe = sys.executable
    
    def check_module(self, module: str) -> bool:
        """Check if a Python module is installed"""
        try:
            __import__(module)
            return True
        except ImportError:
            return False
    
    def check_pip_installed(self, package: str) -> bool:
        """Check if package is installed via pip"""
        try:
            cmd = [self.python_exe, "-m", "pip", "show", package]
            result = subprocess.run(cmd, capture_output=True, text=True, creationflags=CREATE_NO_WINDOW, timeout=10)
            return result.returncode == 0 and "Name:" in result.stdout
        except Exception as e:
            logger.error(f"Error checking pip package {package}: {e}")
            return False
    
    def check_all(self) -> List[str]:
        """Check all dependencies and return missing ones"""
        missing = []
        for dep, info in self.dependencies.items():
            if dep == "ffmpeg":
                if not shutil.which("ffmpeg"):
                    local_ffmpeg = os.path.join(SCRIPT_DIR, "ffmpeg", "ffmpeg.exe")
                    if not os.path.exists(local_ffmpeg):
                        missing.append(dep)
                    else:
                        ffmpeg_dir = os.path.dirname(local_ffmpeg)
                        if ffmpeg_dir not in os.environ.get("PATH", ""):
                            os.environ["PATH"] = f"{ffmpeg_dir};{os.environ.get('PATH', '')}"
            else:
                import_name = info.get("import_name")
                if import_name:
                    if not self.check_module(import_name):
                        if not self.check_pip_installed(info["pip"]):
                            missing.append(dep)
        
        return missing
    
    def install_dependency(self, dep_name: str) -> Tuple[bool, str]:
        """Install a dependency"""
        try:
            if dep_name == "ffmpeg":
                return self.install_ffmpeg()
            
            info = self.dependencies[dep_name]
            
            if self.check_pip_installed(info["pip"]):
                return True, f"{dep_name} is already installed"
            
            cmd = [self.python_exe, "-m", "pip", "install", info["pip"], "--upgrade"]
            if info["version"]:
                cmd = [self.python_exe, "-m", "pip", "install", f"{info['pip']}=={info['version']}"]
            
            result = subprocess.run(cmd, capture_output=True, text=True, creationflags=CREATE_NO_WINDOW, timeout=300)
            
            if result.returncode == 0 or "Requirement already satisfied" in result.stdout:
                if self.check_module(info["import_name"]):
                    return True, f"Successfully installed {dep_name}"
                else:
                    return False, f"Installation reported success but module still not importable"
            else:
                return False, f"Installation failed: {result.stderr}"
        
        except subprocess.TimeoutExpired:
            return False, f"Installation timeout for {dep_name}"
        except Exception as e:
            return False, f"Installation error: {str(e)}"
    
    def install_ffmpeg(self) -> Tuple[bool, str]:
        """Install ffmpeg"""
        try:
            if shutil.which("ffmpeg"):
                return True, "ffmpeg is already available in PATH"
            
            local_ffmpeg = os.path.join(SCRIPT_DIR, "ffmpeg", "ffmpeg.exe")
            if os.path.exists(local_ffmpeg):
                ffmpeg_dir = os.path.dirname(local_ffmpeg)
                os.environ["PATH"] = f"{ffmpeg_dir};{os.environ.get('PATH', '')}"
                return True, "ffmpeg found in local directory"
            
            temp_dir = tempfile.gettempdir()
            zip_path = os.path.join(temp_dir, "ffmpeg.zip")
            
            urls = [
                "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
                "https://github.com/GyanD/codexffmpeg/releases/download/6.0/ffmpeg-6.0-essentials_build.zip"
            ]
            
            for url in urls:
                try:
                    logger.info(f"Downloading ffmpeg from {url}")
                    urllib.request.urlretrieve(url, zip_path, timeout=60)
                    break
                except Exception as e:
                    logger.error(f"Failed to download from {url}: {e}")
                    continue
            else:
                return False, "All ffmpeg download URLs failed"
            
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(temp_dir)
            
            ffmpeg_exe = None
            for root, dirs, files in os.walk(temp_dir):
                if "ffmpeg.exe" in files:
                    ffmpeg_exe = os.path.join(root, "ffmpeg.exe")
                    break
            
            if not ffmpeg_exe or not os.path.exists(ffmpeg_exe):
                return False, "ffmpeg.exe not found in downloaded archive"
            
            dest_dir = os.path.join(SCRIPT_DIR, "ffmpeg")
            os.makedirs(dest_dir, exist_ok=True)
            dest_path = os.path.join(dest_dir, "ffmpeg.exe")
            shutil.copy(ffmpeg_exe, dest_path)
            
            os.environ["PATH"] = f"{dest_dir};{os.environ.get('PATH', '')}"
            
            if shutil.which("ffmpeg"):
                return True, "ffmpeg installed successfully"
            else:
                return False, "ffmpeg installed but not found in PATH"
        
        except Exception as e:
            logger.error(f"ffmpeg installation error: {traceback.format_exc()}")
            return False, f"Installation error: {str(e)}"

class DependencyDialog(QDialog):
    """Modern dialog for dependency installation"""
    def __init__(self, missing_deps: List[str], checker: DependencyChecker, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Missing Dependencies")
        self.setMinimumSize(600, 500)
        self.setModal(True)
        self.checker = checker
        self.missing_deps = missing_deps
        self.installation_success = False
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        title = QLabel("⚠️ Missing Dependencies Detected")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #f59e0b;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        info_text = f"The following dependencies are missing:\n\n{', '.join(self.missing_deps)}\n\n"
        info_text += "Click 'Install All' to automatically install them."
        info = QLabel(info_text)
        info.setWordWrap(True)
        info.setStyleSheet("color: #f8fafc; font-size: 13px;")
        info.setAlignment(Qt.AlignCenter)
        layout.addWidget(info)
        
        output_label = QLabel("Installation Output:")
        output_label.setStyleSheet("color: #cbd5e1; font-weight: bold;")
        layout.addWidget(output_label)
        
        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet("""
            QTextEdit {
                background-color: #0a0a0a;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 10px;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: 11px;
            }
        """)
        layout.addWidget(self.output)
        
        self.progress_bar = ModernProgressBar()
        self.progress_bar.setRange(0, len(self.missing_deps))
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)
        
        btn_layout = QHBoxLayout()
        
        self.install_btn = ModernButton("🔧 Install All")
        self.install_btn.clicked.connect(self.install_all_deps)
        btn_layout.addWidget(self.install_btn)
        
        self.close_btn = ModernButton("✖ Cancel")
        self.close_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.close_btn)
        
        layout.addLayout(btn_layout)
        
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
            }
            QLabel {
                color: #f8fafc;
            }
        """)
    
    def install_all_deps(self):
        """Install all missing dependencies"""
        self.install_btn.setEnabled(False)
        self.output.clear()
        self.output.append("=== Starting Installation ===\n")
        
        success_count = 0
        total = len(self.missing_deps)
        
        for i, dep in enumerate(self.missing_deps):
            self.output.append(f"\n[{i+1}/{total}] Installing {dep}...")
            QApplication.processEvents()
            
            success, message = self.checker.install_dependency(dep)
            
            if success:
                self.output.append(f"✓ SUCCESS: {message}")
                success_count += 1
            else:
                self.output.append(f"✗ FAILED: {message}")
            
            self.progress_bar.setValue(i + 1)
            QApplication.processEvents()
        
        self.output.append(f"\n\n=== Installation Complete ===")
        self.output.append(f"Success: {success_count}/{total}")
        
        if success_count == total:
            self.output.append("\n✓ All dependencies installed successfully!")
            self.installation_success = True
            self.close_btn.setText("✓ Continue")
            self.close_btn.clicked.disconnect()
            self.close_btn.clicked.connect(self.accept)
        else:
            failed_count = total - success_count
            self.output.append(f"\n⚠️ {failed_count} dependencies failed to install.")
            self.output.append("The application may not work correctly.")
            self.close_btn.setText("⚠️ Continue Anyway")
            self.close_btn.clicked.disconnect()
            self.close_btn.clicked.connect(self.accept)
        
        self.install_btn.setEnabled(True)

# ==================== THUMBNAIL DOWNLOADER ====================
class ThumbnailDownloader(QThread):
    """Asynchronous thumbnail downloader with smart queuing and throttling"""
    thumbnail_ready = pyqtSignal(str, str)
    
    def __init__(self):
        super().__init__()
        self.queue = queue.Queue()
        self._running = True
        self.downloaded = set()  # Track downloaded thumbnails
        self.max_cache_size = 500  # ✅ FIX: Increased from 100 to 500
        self.active_downloads = 0  # ✅ NEW: Track active downloads
        self.max_concurrent = 3  # ✅ NEW: Limit concurrent downloads
    
    def add_to_queue(self, video_id: str, thumb_url: str):
        # Skip if already downloaded
        if video_id not in self.downloaded:
            self.queue.put((video_id, thumb_url))
    
    def run(self):
        while self._running:
            try:
                # ✅ FIX: Throttle concurrent downloads to prevent overwhelming the system
                if self.active_downloads >= self.max_concurrent:
                    import time
                    time.sleep(0.1)  # Wait 100ms before checking again
                    continue
                
                video_id, thumb_url = self.queue.get(timeout=1)
                
                # Check cache limit
                if len(self.downloaded) >= self.max_cache_size:
                    # Clear oldest thumbnails
                    self.clean_old_thumbnails()
                
                self.active_downloads += 1
                try:
                    self.download_thumbnail(video_id, thumb_url)
                    self.downloaded.add(video_id)
                finally:
                    self.active_downloads -= 1
                
            except queue.Empty:
                continue
            except Exception as e:
                self.active_downloads -= 1
                logger.error(f"Thumbnail download error: {e}")
    
    def download_thumbnail(self, video_id: str, thumb_url: str):
        thumb_path = os.path.join(THUMB_CACHE_DIR, f"{video_id}.jpg")
        
        # Skip if already exists
        if os.path.exists(thumb_path):
            self.thumbnail_ready.emit(video_id, thumb_path)
            return
        
        try:
            response = requests.get(thumb_url, timeout=10)
            if response.status_code == 200:
                with open(thumb_path, 'wb') as f:
                    f.write(response.content)
                self.thumbnail_ready.emit(video_id, thumb_path)
                logger.debug(f"Thumbnail downloaded: {video_id}")
        except Exception as e:
            logger.error(f"Failed to download thumbnail for {video_id}: {e}")
    
    def clean_old_thumbnails(self):
        """Clean old thumbnails to free memory"""
        try:
            files = os.listdir(THUMB_CACHE_DIR)
            if len(files) > self.max_cache_size:
                # Sort by modification time
                files_with_time = [(f, os.path.getmtime(os.path.join(THUMB_CACHE_DIR, f))) 
                                  for f in files]
                files_with_time.sort(key=lambda x: x[1])
                
                # Remove oldest 20%
                to_remove = int(len(files) * 0.2)
                for f, _ in files_with_time[:to_remove]:
                    try:
                        os.remove(os.path.join(THUMB_CACHE_DIR, f))
                        # ✅ NEW: Remove from downloaded set too
                        video_id = f.replace('.jpg', '')
                        if video_id in self.downloaded:
                            self.downloaded.remove(video_id)
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error cleaning thumbnails: {e}")
    
    def stop(self):
        self._running = False
        self.terminate()
        self.wait()

# ==================== INFO EXTRACTOR ====================
class InfoExtractor(QThread):
    """Extract video information from YouTube URLs"""
    finished = pyqtSignal(list, int, str)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, int)
    
    def __init__(self, url: str, is_playlist: bool = True, playlist_index: int = 0, 
                 cookies_path: Optional[str] = None, proxy: Optional[str] = None):
        super().__init__()
        self.url = url
        self.is_playlist = is_playlist
        self.playlist_index = playlist_index
        self.cookies_path = cookies_path
        self.proxy = proxy
        self._running = True
    
    
    def extract_common_formats(self, videos: List[Dict]) -> Dict[str, List]:
        """Extract most common video and audio formats across all videos"""
        try:
            video_heights = {}
            audio_bitrates = {}

            for video in videos[:min(50, len(videos))]:  # Sample first 50 videos
                try:
                    ydl_opts = {
                        'quiet': True,
                        'no_warnings': True,
                        'noplaylist': True,
                        'cookiefile': self.cookies_path,
                        'proxy': self.proxy
                    }

                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(video['url'], download=False)

                        for fmt in info.get('formats', []):
                            # Video formats
                            if fmt.get('vcodec') != 'none' and fmt.get('height'):
                                height = fmt['height']
                                video_heights[height] = video_heights.get(height, 0) + 1

                            # Audio formats
                            if fmt.get('acodec') != 'none' and fmt.get('abr'):
                                abr = int(fmt['abr'])
                                audio_bitrates[abr] = audio_bitrates.get(abr, 0) + 1

                except Exception as e:
                    logger.debug(f"Format check failed for {video['title']}: {e}")
                    continue

            # Get formats that appear in at least 70% of videos
            threshold = len(videos) * 0.7

            common_video = sorted([h for h, count in video_heights.items() if count >= threshold])
            common_audio = sorted([a for a, count in audio_bitrates.items() if count >= threshold])

            # Add standard fallbacks
            standard_video = [144, 240, 360, 480, 720, 1080, 1440, 2160]
            standard_audio = [64, 96, 128, 192, 256, 320]

            final_video = sorted(list(set(common_video + standard_video)))
            final_audio = sorted(list(set(common_audio + standard_audio)))

            return {
                'video': final_video,
                'audio': final_audio
            }

        except Exception as e:
            logger.error(f"Format extraction error: {e}")
            return {
                'video': [144, 240, 360, 480, 720, 1080, 1440, 2160],
                'audio': [64, 96, 128, 192, 256, 320]
            }        
    
    def stop(self):
        self._running = False
        self.terminate()
        self.wait()
    
    def run(self):
        """Extract video information with enhanced error handling"""
        if not self._running:
            return
        
        try:
            videos = []
            playlist_title = "Unknown Playlist"
            
            # ✅ FIX: Log start
            logger.info(f"🔍 Starting info extraction for: {self.url}")
            
            # OPTIMIZED: Add playlist limits and faster extraction
            ydl_opts = {
                'quiet': False,  # ✅ CHANGED: Enable output for debugging
                'extract_flat': 'in_playlist' if self.is_playlist else False,
                'cookiefile': self.cookies_path,
                'proxy': self.proxy,
                'no_warnings': False,  # ✅ CHANGED: Show warnings
                'ignoreerrors': True,
                'no_color': True,
                'playlist_items': '1-500',
                'socket_timeout': 30,  # ✅ NEW: Add timeout
            }
            
            logger.info(f"📡 yt-dlp options: {ydl_opts}")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                logger.info("⏳ Extracting video info...")
                self.progress.emit(0, 1)  # ✅ NEW: Emit initial progress
                
                info = ydl.extract_info(self.url, download=False)
                
                if not info:
                    raise Exception("yt-dlp returned empty info")
                
                logger.info(f"✅ Info extracted. Type: {'playlist' if self.is_playlist else 'single video'}")
                
                if self.is_playlist:
                    playlist_title = info.get('title', 'Unknown Playlist')
                    entries = info.get('entries', [])
                    total = len(entries)
                    
                    logger.info(f"📋 Processing {total} playlist entries")
                    
                    if total > 200:
                        logger.warning(f"⚠️ Large playlist detected: {total} videos")
                    
                    for idx, entry in enumerate(entries):
                        if not self._running:
                            logger.info("🛑 Extraction cancelled by user")
                            return
                        
                        self.progress.emit(idx + 1, total)
                        
                        if entry:
                            try:
                                video_data = self.process_video_entry(entry, playlist_title)
                                videos.append(video_data)
                                
                                # ✅ NEW: Log every 10 videos
                                if (idx + 1) % 10 == 0:
                                    logger.info(f"📊 Processed {idx + 1}/{total} videos")
                            except Exception as e:
                                logger.error(f"❌ Failed to process entry {idx}: {e}")
                                continue
                        
                        # Yield control every 10 videos
                        if idx % 10 == 0:
                            import time
                            time.sleep(0.01)
                else:
                    logger.info("📹 Processing single video")
                    playlist_title = info.get('title', 'Individual Video')
                    video_data = self.process_video_entry(info, playlist_title)
                    videos = [video_data]
                    logger.info(f"✅ Single video processed: {video_data['title']}")
            
            if self._running:
                logger.info(f"✅ Emitting {len(videos)} videos to UI")
                self.finished.emit(videos, self.playlist_index, playlist_title)
            else:
                logger.info("🛑 Extraction stopped before completion")
                
        except Exception as e:
            error_msg = str(e)
            logger.error(f"❌ Info extraction error: {error_msg}")
            logger.error(f"📋 Traceback: {traceback.format_exc()}")
            
            if self._running:
                # ✅ FIX: Provide more context
                if "Video unavailable" in error_msg:
                    self.error.emit(f"Video unavailable or private: {self.url}")
                elif "Sign in to confirm" in error_msg:
                    self.error.emit("Video requires age verification. Try importing cookies.")
                elif "HTTP Error 429" in error_msg:
                    self.error.emit("Rate limited by YouTube. Wait a few minutes and try again.")
                elif "timeout" in error_msg.lower():
                    self.error.emit("Connection timeout. Check your internet connection.")
                else:
                    self.error.emit(f"Error fetching info: {error_msg}")

    def process_video_entry(self, entry: Dict, playlist_title: str) -> Dict:
        video_id = entry.get('id', '')
        thumb_url = entry.get('thumbnail', f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg" if video_id else '')
        
        return {
            'id': video_id,
            'title': entry.get('title', 'Unknown Title'),
            'thumbnail': thumb_url,
            'url': f"https://www.youtube.com/watch?v={video_id}",
            'size': entry.get('filesize', 0),
            'duration': entry.get('duration', 0),
            'views': entry.get('view_count', 0),
            'likes': entry.get('like_count', 0),
            'upload_date': entry.get('upload_date', ''),
            'channel': entry.get('uploader', ''),
            'description': entry.get('description', ''),
            'tags': entry.get('tags', []),
            'category': entry.get('category', ''),
            'comment_count': entry.get('comment_count', 0),
            'playlist_index': self.playlist_index,
            'playlist_title': playlist_title,
            'notes': ''
        }

# ==================== VIDEO DOWNLOADER ====================
class VideoDownloader(QThread):
    """Download videos with progress tracking and fragment merging"""
    progress = pyqtSignal(str, int, str, str)
    finished = pyqtSignal(str, int)
    error = pyqtSignal(str, str)
    
    def __init__(self, video_info: Dict, output_path: str, video_quality: str, 
                 audio_quality: str, index: int, audio_only: bool, video_only: bool,
                 cookies_path: Optional[str] = None, proxy: Optional[str] = None,
                 max_retries: int = 3, bandwidth_limit: int = 0):
        super().__init__()
        self.video_info = video_info
        self.output_path = output_path
        self.video_quality = video_quality
        self.audio_quality = audio_quality
        self.index = index
        self.audio_only = audio_only
        self.video_only = video_only
        self.cookies_path = cookies_path
        self.proxy = proxy
        self.max_retries = max_retries
        self.bandwidth_limit = bandwidth_limit
        self._running = True
        self._paused = False
        self.retry_count = 0
    
    def stop(self):
        self._running = False
        self.terminate()
        self.wait()
    
    def pause(self):
        self._paused = True
    
    def resume(self):
        self._paused = False
    
    def set_bandwidth_limit(self, limit: int):
        self.bandwidth_limit = limit
    
    def run(self):
        """Download videos with PROPER fragment merging"""
        try:
            os.makedirs(self.output_path, exist_ok=True)
            if not os.access(self.output_path, os.W_OK):
                raise Exception(f"Output folder not writable: {self.output_path}")
        except Exception as e:
            logger.error(f"Output folder error: {e}")
            self.error.emit(self.video_info['title'], str(e))
            return
        
        while self.retry_count <= self.max_retries and self._running:
            try:
                title = self.video_info['title']
                safe_title = re.sub(r'[\\/*?:"<>|]', '', title)
                index_str = f"{self.video_info['playlist_index']}.{self.index}"
                filename = f"{index_str} {safe_title}"
                
                # ✅ Detect format type
                logger.info(f"🔍 Detecting format type for: {title}")
                
                try:
                    check_opts = {
                        'quiet': True,
                        'no_warnings': True,
                        'format': 'bestvideo+bestaudio/best',
                        'cookiefile': self.cookies_path,
                        'proxy': self.proxy,
                    }
                    
                    with yt_dlp.YoutubeDL(check_opts) as ydl:
                        info = ydl.extract_info(self.video_info['url'], download=False)
                        formats = info.get('formats', [])
                        
                        has_video_only = any(f.get('vcodec') != 'none' and f.get('acodec') == 'none' for f in formats)
                        has_audio_only = any(f.get('acodec') != 'none' and f.get('vcodec') == 'none' for f in formats)
                        
                        use_separated_streams = has_video_only and has_audio_only
                        
                        logger.info(f"📊 Strategy: {'SEPARATED streams' if use_separated_streams else 'COMBINED format'}")
                        
                except Exception as e:
                    logger.warning(f"Format detection failed: {e}")
                    use_separated_streams = True
                
                # ✅ Build format string
                if self.audio_only:
                    format_str = f"bestaudio[abr<={self.audio_quality}]/bestaudio"
                    output_ext = ".mp3"
                
                elif self.video_only:
                    if ':' in self.video_quality and self.video_quality.count(':') == 2:
                        fmt, height, fps = self.video_quality.split(':')
                        
                        if use_separated_streams:
                            format_str = (
                                f"bestvideo[height={height}][fps={fps}][ext={fmt}]/"
                                f"bestvideo[height={height}][fps<={fps}][ext={fmt}]/"
                                f"bestvideo[height={height}][ext={fmt}]/"
                                f"bestvideo[height<={height}][ext={fmt}]/"
                                f"bestvideo[ext={fmt}]"
                            )
                        else:
                            format_str = (
                                f"best[height={height}][fps={fps}][ext={fmt}]/"
                                f"best[height={height}][ext={fmt}]/"
                                f"best[height<={height}][ext={fmt}]/"
                                f"best[ext={fmt}]"
                            )
                        
                        output_ext = f".{fmt}"
                    else:
                        height = self.video_quality.split(':')[1]
                        fmt = self.video_quality.split(':')[0]
                        
                        if use_separated_streams:
                            format_str = f"bestvideo[height={height}][ext={fmt}]/bestvideo[height<={height}][ext={fmt}]/bestvideo[ext={fmt}]"
                        else:
                            format_str = f"best[height={height}][ext={fmt}]/best[height<={height}][ext={fmt}]/best[ext={fmt}]"
                        
                        output_ext = f".{fmt}"
                
                else:
                    # Normal mode: video + audio
                    if ':' in self.video_quality and self.video_quality.count(':') == 2:
                        fmt, height, fps = self.video_quality.split(':')
                        
                        if use_separated_streams:
                            format_str = (
                                f"bestvideo[height={height}][fps={fps}][ext={fmt}]+bestaudio/"
                                f"bestvideo[height={height}][fps<={fps}][ext={fmt}]+bestaudio/"
                                f"bestvideo[height={height}][ext={fmt}]+bestaudio/"
                                f"bestvideo[height<={height}][ext={fmt}]+bestaudio/"
                                f"best[height<={height}][ext={fmt}]"
                            )
                        else:
                            format_str = (
                                f"best[height={height}][fps={fps}][ext={fmt}]/"
                                f"best[height={height}][ext={fmt}]/"
                                f"best[height<={height}][ext={fmt}]/"
                                f"best[ext={fmt}]"
                            )
                        
                        output_ext = f".{fmt}"
                    else:
                        height = self.video_quality.split(':')[1]
                        fmt = self.video_quality.split(':')[0]
                        
                        if use_separated_streams:
                            format_str = f"bestvideo[height={height}][ext={fmt}]+bestaudio/bestvideo[height<={height}][ext={fmt}]+bestaudio/best[ext={fmt}]"
                        else:
                            format_str = f"best[height={height}][ext={fmt}]/best[height<={height}][ext={fmt}]/best[ext={fmt}]"
                        
                        output_ext = f".{fmt}"
                
                def progress_hook(d):
                    if not self._running:
                        raise Exception("Download cancelled")
                    
                    while self._paused:
                        if not self._running:
                            raise Exception("Download cancelled")
                        self.msleep(100)
                    
                    if d['status'] == 'downloading':
                        try:
                            if '_percent_str' in d:
                                percent_str = d['_percent_str'].replace('%', '').strip()
                                percent = float(percent_str)
                            elif 'total_bytes' in d and 'downloaded_bytes' in d:
                                percent = (d['downloaded_bytes'] / d['total_bytes']) * 100
                            elif 'total_bytes_estimate' in d and 'downloaded_bytes' in d:
                                percent = (d['downloaded_bytes'] / d['total_bytes_estimate']) * 100
                            else:
                                percent = 0
                            
                            speed = d.get('speed', 0)
                            speed_str = f"{speed/1024/1024:.2f} MB/s" if speed else d.get('_speed_str', 'Unknown')
                            eta = d.get('_eta_str', 'Unknown')
                            
                            self.progress.emit(title, int(percent), speed_str, eta)
                        except Exception as e:
                            logger.error(f"Progress parsing error: {e}")
                    
                    elif d['status'] == 'finished':
                        # ✅ Show merging status
                        self.progress.emit(title, 95, "Merging...", "0s")
                
                # ✅ CRITICAL: yt-dlp options with PROPER merging
                ydl_opts = {
                    'format': format_str,
                    'outtmpl': os.path.join(self.output_path, f"{filename}{output_ext}"),
                    'progress_hooks': [progress_hook],
                    'quiet': True,
                    'no_color': True,
                    'merge_output_format': self.video_quality.split(':')[0] if not self.audio_only else 'mp3',
                    'concurrent_fragments': 4,
                    'cookiefile': self.cookies_path,
                    'proxy': self.proxy,
                    'ratelimit': self.bandwidth_limit * 1024 if self.bandwidth_limit > 0 else None,
                    'prefer_free_formats': False,
                    
                    # ✅ CRITICAL: Fragment handling options
                    'keepvideo': False,  # Delete fragments after merging
                    'fixup': 'detect_or_warn',  # Auto-fix issues
                    'fragment_retries': 10,  # Retry failed fragments
                    'skip_unavailable_fragments': False,  # Fail if fragments missing
                    
                    # ✅ Post-processing for proper merging
                    'postprocessors': [],
                }
                
                # ✅ Add audio extraction for audio-only mode
                if self.audio_only:
                    ydl_opts['postprocessors'].append({
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': self.audio_quality,
                    })
                
                # ✅ Add metadata embedding
                ydl_opts['postprocessors'].append({
                    'key': 'FFmpegMetadata',
                    'add_metadata': True,
                })
                
                # ✅ Ensure ffmpeg is available for merging
                if not shutil.which('ffmpeg'):
                    local_ffmpeg = os.path.join(SCRIPT_DIR, "ffmpeg", "ffmpeg.exe")
                    if os.path.exists(local_ffmpeg):
                        ffmpeg_dir = os.path.dirname(local_ffmpeg)
                        os.environ["PATH"] = f"{ffmpeg_dir};{os.environ.get('PATH', '')}"
                
                logger.info(f"📥 Downloading with format: {format_str}")
                
                # ✅ Download with yt-dlp (handles merging automatically)
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([self.video_info['url']])
                
                # ✅ Wait for merge to complete
                expected_file = os.path.join(self.output_path, f"{filename}{output_ext}")
                
                # Wait up to 30 seconds for file to appear
                wait_count = 0
                while not os.path.exists(expected_file) and wait_count < 30:
                    self.msleep(1000)
                    wait_count += 1
                    self.progress.emit(title, 98, "Finalizing...", f"{30-wait_count}s")
                
                if os.path.exists(expected_file):
                    # ✅ File successfully merged and saved
                    logger.info(f"✅ Download completed: {expected_file}")
                    self.progress.emit(title, 100, "Done", "0s")
                    
                    if self._running:
                        self.finished.emit(title, self.index)
                        break
                else:
                    raise Exception("Output file not found after download")
            
            except Exception as e:
                logger.error(f"Download error for {self.video_info['title']}: {e} (retry {self.retry_count}/{self.max_retries})")
                self.retry_count += 1
                if self.retry_count > self.max_retries or not self._running:
                    if self._running:
                        self.error.emit(title, f"Failed after {self.max_retries} retries: {str(e)}")
                    break

                    
# ==================== CONFIGURATION MANAGER ====================
class ConfigManager:
    """Manages application configuration"""
    DEFAULT_CONFIG = {
        "log_path": LOG_FILE,
        "output_folder": os.path.expanduser("~/Downloads"),
        "theme": "dark",
        
        "quality": "mp4:720",
        "audio_quality": "128",
        "max_retries": 3,
        "bandwidth_limit": 0,
        "font": "Segoe UI",
        "font_size": 10,
        "language": "en",
        "splash_duration": 3.3,  # Duration in seconds
        "splash_video_path": None,  # MP4 video path
        "proxy": "",
        "schedule_time": "",
        "auto_retry": True,
        "cookies_path": None,
        "tab_styles": {},
        "custom_accent_color": "#6366f1",
        "gradient_type": "linear",
        "gradient_color1": "#1e1e2e",
        "gradient_color2": "#2a2a3e",
        "splash_bg_image": None,
        "splash_bg_color": "#1e1e2e",
        "splash_gradient_type": "linear",
        "splash_crop_data": None,
        "splash_width": 500,
        "splash_height": 300,
        "splash_font": "Segoe UI",
        "splash_font_size": 14,
        "splash_title_color": "#ffffff",
        "splash_text_color": "#cbd5e1",
        "splash_overlay_enabled": True
    }
    
    @staticmethod
    def load() -> Dict:
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    return {**ConfigManager.DEFAULT_CONFIG, **config}
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
        return ConfigManager.DEFAULT_CONFIG.copy()
    
    @staticmethod
    def save(config: Dict):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
            logger.info("Configuration saved successfully")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")

# ==================== STATE MANAGER ====================
class StateManager:
    """Manages application state persistence"""
    
    @staticmethod
    def save_state(window_instance):
        """Save current application state"""
        state = {
            "videos": window_instance.videos,
            "download_queue": window_instance.download_queue,
            "current_view_index": window_instance.current_view_index,
            "playlist_count": window_instance.playlist_count,
            "url_input": window_instance.url_input.text(),
            "quality": window_instance.quality_selector.currentText(),
            "audio_quality": window_instance.audio_selector.currentText(),
            "audio_only": window_instance.audio_only.isChecked(),
            "video_only": window_instance.video_only.isChecked(),
            "output_folder": window_instance.folder_input.text(),
            "config": window_instance.config
        }
        try:
            with open(LAST_STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=4)
            logger.info("State saved successfully")
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
    
    @staticmethod
    def load_state() -> Optional[Dict]:
        """Load saved application state"""
        if os.path.exists(LAST_STATE_FILE):
            try:
                with open(LAST_STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load state: {e}")
        return None
    
    @staticmethod
    def clear_state():
        """Remove saved state file"""
        try:
            if os.path.exists(LAST_STATE_FILE):
                os.remove(LAST_STATE_FILE)
        except Exception as e:
            logger.error(f"Failed to clear state: {e}")

# ==================== FORMAT CHECKER COMPONENTS ====================
class FormatFetcher(QThread):
    """Fetch available formats for a video without blocking UI"""
    finished = pyqtSignal(dict, dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(str, int, int) 
    
    def __init__(self, video_url: str, cookies_path: Optional[str] = None, proxy: Optional[str] = None):
        super().__init__()
        self.video_url = video_url
        self.cookies_path = cookies_path
        self.proxy = proxy
        self._running = True
    
    def stop(self):
        self._running = False
        self.terminate()
        self.wait()
    
    def run(self):
        """Fetch formats in background thread - FIXED to show video-only and audio-only"""
        if not self._running:
            return
        
        try:
            self.progress.emit("Connecting to YouTube...", 1, 4)
            
            ydl_opts = {
                'quiet': False,
                'no_warnings': False,
                'noplaylist': True,
                'cookiefile': self.cookies_path,
                'proxy': self.proxy,
                'format': 'all',
                'youtube_include_dash_manifest': True,
                'youtube_include_hls_manifest': True,
            }
            
            logger.info(f"🔍 Fetching formats for: {self.video_url}")
            
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                if not self._running:
                    return

                self.progress.emit("Extracting video data...", 2, 4)
                info = ydl.extract_info(self.video_url, download=False)
                
                if not info:
                    self.error.emit("Failed to fetch video information")
                    return
                
                if not self._running:
                    return
                
                self.progress.emit("Processing formats...", 3, 4)
                
                video_info = {
                    'title': info.get('title', 'Unknown'),
                    'duration': info.get('duration', 0),
                    'uploader': info.get('uploader', 'Unknown'),
                    'view_count': info.get('view_count', 0),
                    'thumbnail': info.get('thumbnail', ''),
                }
                
                formats = []
                seen_formats = set()
                raw_formats = info.get('formats', [])
                
                logger.info(f"📋 Found {len(raw_formats)} raw formats")
                
                if not raw_formats:
                    self.error.emit("No formats found for this video")
                    return
                
                for fmt in raw_formats:
                    if not self._running:
                        return
                    
                    format_id = fmt.get('format_id', '')
                    ext = fmt.get('ext', 'unknown')
                    vcodec = fmt.get('vcodec', 'none')
                    acodec = fmt.get('acodec', 'none')
                    
                    # ✅ Video-only formats (acodec == 'none')
                    if vcodec != 'none' and acodec == 'none':
                        height = fmt.get('height', 0)
                        fps = fmt.get('fps', 0)
                        filesize = fmt.get('filesize') or fmt.get('filesize_approx', 0)
                        tbr = fmt.get('tbr', 0)
                        
                        key = f"video_{format_id}_{height}_{ext}_{fps}"
                        if key not in seen_formats and height > 0:
                            seen_formats.add(key)
                            formats.append({
                                'type': 'video',
                                'format_id': format_id,
                                'ext': ext,
                                'resolution': fmt.get('resolution', f'{height}p'),
                                'height': height,
                                'fps': fps,
                                'filesize': filesize,
                                'tbr': tbr,
                                'vcodec': vcodec,
                                'quality_label': f"{height}p @ {fps}fps" if fps else f"{height}p"
                            })
                    
                    # ✅ Audio-only formats (vcodec == 'none')
                    elif acodec != 'none' and vcodec == 'none':
                        abr = fmt.get('abr', 0)
                        filesize = fmt.get('filesize') or fmt.get('filesize_approx', 0)
                        asr = fmt.get('asr', 0)
                        
                        key = f"audio_{format_id}_{abr}_{ext}"
                        if key not in seen_formats and abr > 0:
                            seen_formats.add(key)
                            formats.append({
                                'type': 'audio',
                                'format_id': format_id,
                                'ext': ext,
                                'abr': abr,
                                'acodec': acodec,
                                'filesize': filesize,
                                'asr': asr,
                                'quality_label': f"{int(abr)}kbps ({acodec})" if abr else 'unknown'
                            })
                    
                    # ✅ Combined formats (video + audio)
                    # ✅ Combined formats (both video + audio in one file)
                    elif vcodec != 'none' and acodec != 'none':
                        height = fmt.get('height', 0)
                        fps = fmt.get('fps', 0)
                        filesize = fmt.get('filesize') or fmt.get('filesize_approx', 0)
                        tbr = fmt.get('tbr', 0)
                        abr = fmt.get('abr', 0)  # ✅ Audio bitrate
                        vbr = fmt.get('vbr', 0)  # ✅ Video bitrate
                        asr = fmt.get('asr', 0)  # ✅ Audio sample rate
                        
                        key = f"combined_{format_id}_{height}_{ext}_{fps}"
                        if key not in seen_formats and height > 0:
                            seen_formats.add(key)
                            
                            # ✅ Calculate approximate audio bitrate if not provided
                            if not abr and tbr and vbr:
                                abr = tbr - vbr
                            elif not abr and tbr:
                                # Rough estimate: assume video is 90% of total bitrate
                                abr = tbr * 0.1
                            
                            formats.append({
                                'type': 'combined',
                                'format_id': format_id,
                                'ext': ext,
                                'resolution': fmt.get('resolution', f'{height}p'),
                                'height': height,
                                'fps': fps,
                                'filesize': filesize,
                                'tbr': tbr,
                                'vbr': vbr,  # ✅ NEW
                                'abr': abr,  # ✅ NEW
                                'asr': asr,  # ✅ NEW
                                'vcodec': vcodec,
                                'acodec': acodec,
                                'quality_label': f"{height}p @ {fps}fps" if fps else f"{height}p"
                            })
                # Sort formats
                video_formats = sorted(
                    [f for f in formats if f['type'] == 'video'],
                    key=lambda x: (x['height'], x['fps']),
                    reverse=True
                )
                audio_formats = sorted(
                    [f for f in formats if f['type'] == 'audio'],
                    key=lambda x: x['abr'],
                    reverse=True
                )
                combined_formats = sorted(
                    [f for f in formats if f['type'] == 'combined'],
                    key=lambda x: (x['height'], x['fps']),
                    reverse=True
                )
                
                logger.info(f"✅ Processed - Video: {len(video_formats)}, Audio: {len(audio_formats)}, Combined: {len(combined_formats)}")
                
                all_formats = {
                    'video': video_formats,
                    'audio': audio_formats,
                    'combined': combined_formats
                }
                
                if not any([video_formats, audio_formats, combined_formats]):
                    self.error.emit("No valid formats found for this video")
                    return
                
                self.progress.emit("Complete!", 4, 4)
                
                if self._running:
                    self.finished.emit(video_info, all_formats)
            
        except Exception as e:
            if self._running:
                error_msg = f"Failed to fetch formats: {str(e)}"
                self.error.emit(error_msg)
                logger.error(f"Format fetch error: {e}")
                logger.error(traceback.format_exc())
class FormatCheckerDialog(QDialog):
    """Dialog to display and select video formats - COMPLETE FIXED VERSION"""
    
    def __init__(self, video: Dict, config: Dict, parent=None):
        super().__init__(parent)
        self.video = video
        self.config = config
        self.fetcher = None
        self.formats_data = None
        
        self.setWindowTitle(f"Available Formats - {video['title'][:50]}...")
        self.setMinimumSize(900, 700)
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint)
        
        self.init_ui()
        self.start_fetching()
    
    def init_ui(self):
        """Initialize dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Header with video info
        header = QGroupBox("Video Information")
        header.setStyleSheet("""
            QGroupBox {
                background-color: #2a2a3e;
                border: 2px solid #6366f1;
                border-radius: 12px;
                margin-top: 10px;
                padding: 15px;
                font-weight: bold;
                color: #f8fafc;
            }
        """)
        header_layout = QVBoxLayout(header)
        
        self.video_title = QLabel(f"🎹 {self.video['title']}")
        self.video_title.setStyleSheet("font-size: 14px; font-weight: bold; color: #6366f1;")
        self.video_title.setWordWrap(True)
        header_layout.addWidget(self.video_title)
        
        info_layout = QHBoxLayout()
        self.video_channel = QLabel(f"📤 {self.video.get('channel', 'Unknown')}")
        self.video_duration = QLabel(f"⏱️ {self.format_duration(self.video.get('duration', 0))}")
        self.video_views = QLabel(f"👁️ {self.video.get('views', 0):,} views")
        
        for label in [self.video_channel, self.video_duration, self.video_views]:
            label.setStyleSheet("color: #cbd5e1;")
        
        info_layout.addWidget(self.video_channel)
        info_layout.addWidget(self.video_duration)
        info_layout.addWidget(self.video_views)
        info_layout.addStretch()
        header_layout.addLayout(info_layout)
        
        layout.addWidget(header)
        
        # Status label
        self.status_label = QLabel("🔄 Fetching available formats...")
        self.status_label.setStyleSheet("""
            QLabel {
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 10px;
                color: #f8fafc;
                font-weight: bold;
            }
        """)
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setMinimumHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                border-radius: 3px;
                background-color: rgba(255, 255, 255, 0.1);
            }
            QProgressBar::chunk {
                border-radius: 3px;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #6366f1,
                    stop:1 #818cf8
                );
            }
        """)
        layout.addWidget(self.progress_bar)
        
        # Format tabs
        self.format_tabs = QTabWidget()
        self.format_tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 2px solid #3f3f55;
                border-radius: 12px;
                background-color: #1e1e2e;
            }
            QTabBar::tab {
                background: #2a2a3e;
                color: #cbd5e1;
                padding: 12px 24px;
                margin-right: 4px;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: #6366f1;
                color: white;
            }
        """)
        self.format_tabs.setVisible(False)
        layout.addWidget(self.format_tabs)
        
        # Create tables
        self.video_table = self.create_format_table(['Quality', 'Format', 'Codec', 'FPS', 'Size', 'Bitrate'])
        self.audio_table = self.create_format_table(['Quality', 'Format', 'Codec', 'Sample Rate', 'Size'])
        self.combined_table = self.create_format_table(['Quality', 'Format', 'Video Codec', 'Audio Codec', 'Audio kbps', 'FPS', 'Size'])

        
        self.format_tabs.addTab(self.video_table, "🎥 Video Only")
        self.format_tabs.addTab(self.audio_table, "🎵 Audio Only")
        self.format_tabs.addTab(self.combined_table, "🎬 Combined")
        
        # Action buttons
        button_layout = QHBoxLayout()
        
        self.download_btn = QPushButton("⬇️ Download Selected Format")
        self.download_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #10b981, stop:1 #059669);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #10b981;
            }
            QPushButton:disabled {
                background: #64748b;
                color: #94a3b8;
            }
        """)
        self.download_btn.clicked.connect(self.download_selected_format)
        self.download_btn.setEnabled(False)
        button_layout.addWidget(self.download_btn)
        
        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6366f1, stop:1 #4f46e5);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #6366f1;
            }
        """)
        self.refresh_btn.clicked.connect(self.start_fetching)
        button_layout.addWidget(self.refresh_btn)
        
        close_btn = QPushButton("✖ Close")
        close_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ef4444, stop:1 #dc2626);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #ef4444;
            }
        """)
        close_btn.clicked.connect(self.close)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e2e;
            }
            QLabel {
                color: #f8fafc;
            }
        """)

    def create_format_table(self, headers: List[str]) -> QTableWidget:
        """Create a format display table"""
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.setStyleSheet("""
            QTableWidget {
                background-color: #1e1e2e;
                border: none;
                border-radius: 12px;
                gridline-color: #3f3f55;
                color: #f8fafc;
            }
            QTableWidget::item {
                padding: 10px;
                border-bottom: 1px solid #3f3f55;
            }
            QTableWidget::item:selected {
                background-color: rgba(99, 102, 241, 0.3);
            }
            QHeaderView::section {
                background-color: #2a2a3e;
                color: #f8fafc;
                padding: 12px;
                border: none;
                border-bottom: 2px solid #6366f1;
                font-weight: bold;
            }
        """)
        return table

    def format_duration(self, seconds: int) -> str:
        """Format duration"""
        if not seconds:
            return "N/A"
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

        
    def format_filesize(self, size_bytes: int) -> str:
        """Format file size"""
        if not size_bytes:
            return "Unknown"
        
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.2f} TB"
    
    def start_fetching(self):
        """Start fetching formats in background"""
        self.status_label.setText("🔄 Fetching available formats...")
        self.status_label.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.format_tabs.setVisible(False)
        self.download_btn.setEnabled(False)
        
        if self.fetcher:
            self.fetcher.stop()
        
        self.fetcher = FormatFetcher(
            self.video['url'],
            self.config.get('cookies_path'),
            self.config.get('proxy')
        )
        self.fetcher.finished.connect(self.on_formats_fetched)
        self.fetcher.error.connect(self.on_fetch_error)
        self.fetcher.progress.connect(self.on_format_fetch_progress)        
        self.fetcher.start()

    def on_format_fetch_progress(self, message: str, current: int, total: int):
        """✅ FIXED: Update progress during fetching"""
        try:
            if total > 0:
                progress_percent = int((current / total) * 100)
                self.status_label.setText(f"{message} ({current}/{total} - {progress_percent}%)")
                self.progress_bar.setRange(0, total)
                self.progress_bar.setValue(current)
            else:
                self.status_label.setText(message)
                self.progress_bar.setRange(0, 0)
        except Exception as e:
            logger.error(f"Progress update error in dialog: {e}")
            self.status_label.setText(message)
    
    def on_formats_fetched(self, video_info: Dict, formats: Dict):
        """Handle fetched formats"""
        self.formats_data = formats
        
        self.video_channel.setText(f"📤 {video_info.get('uploader', 'Unknown')}")
        self.video_views.setText(f"👁️ {video_info.get('view_count', 0):,} views")
        
        self.populate_video_table(formats['video'])
        self.populate_audio_table(formats['audio'])
        self.populate_combined_table(formats['combined'])
        
        self.progress_bar.setVisible(False)
        self.format_tabs.setVisible(True)
        self.download_btn.setEnabled(True)
        
        total = len(formats['video']) + len(formats['audio']) + len(formats['combined'])
        self.status_label.setText(
            f"✅ Found {total} formats ({len(formats['video'])} video, "
            f"{len(formats['audio'])} audio, {len(formats['combined'])} combined)"
        )
        self.status_label.setStyleSheet("""
            QLabel {
                background-color: #2a2a3e;
                border: 2px solid #10b981;
                border-radius: 8px;
                padding: 10px;
                color: #10b981;
                font-weight: bold;
            }
        """)
    
    def populate_video_table(self, formats: List[Dict]):
        """Populate video formats table"""
        self.video_table.setRowCount(0)
        
        for fmt in formats:
            row = self.video_table.rowCount()
            self.video_table.insertRow(row)
            
            self.video_table.setItem(row, 0, QTableWidgetItem(fmt['quality_label']))
            self.video_table.setItem(row, 1, QTableWidgetItem(fmt['ext'].upper()))
            self.video_table.setItem(row, 2, QTableWidgetItem(fmt['vcodec']))
            self.video_table.setItem(row, 3, QTableWidgetItem(f"{fmt['fps']}fps" if fmt['fps'] else 'N/A'))
            self.video_table.setItem(row, 4, QTableWidgetItem(self.format_filesize(fmt['filesize'])))
            self.video_table.setItem(row, 5, QTableWidgetItem(f"{fmt['tbr']:.0f} kbps" if fmt['tbr'] else 'N/A'))
            
            self.video_table.item(row, 0).setData(Qt.UserRole, fmt)
    
    def populate_audio_table(self, formats: List[Dict]):
        """Populate audio formats table"""
        self.audio_table.setRowCount(0)
        
        for fmt in formats:
            row = self.audio_table.rowCount()
            self.audio_table.insertRow(row)
            
            self.audio_table.setItem(row, 0, QTableWidgetItem(fmt['quality_label']))
            self.audio_table.setItem(row, 1, QTableWidgetItem(fmt['ext'].upper()))
            self.audio_table.setItem(row, 2, QTableWidgetItem(fmt['acodec']))
            self.audio_table.setItem(row, 3, QTableWidgetItem(f"{fmt['asr']} Hz" if fmt['asr'] else 'N/A'))
            self.audio_table.setItem(row, 4, QTableWidgetItem(self.format_filesize(fmt['filesize'])))
            
            self.audio_table.item(row, 0).setData(Qt.UserRole, fmt)
    
    def populate_combined_table(self, formats: List[Dict]):
        """Populate combined formats table WITH AUDIO BITRATE"""
        print(f"🎬 DEBUG: Populating combined table with {len(formats)} formats")
        self.combined_table.setRowCount(0)
        
        for fmt in formats:
            row = self.combined_table.rowCount()
            self.combined_table.insertRow(row)
            
            # Quality (video resolution + fps)
            self.combined_table.setItem(row, 0, QTableWidgetItem(fmt['quality_label']))
            
            # Format
            self.combined_table.setItem(row, 1, QTableWidgetItem(fmt['ext'].upper()))
            
            # Video codec
            self.combined_table.setItem(row, 2, QTableWidgetItem(fmt['vcodec']))
            
            # Audio codec
            self.combined_table.setItem(row, 3, QTableWidgetItem(fmt['acodec']))
            
            # ✅ Audio bitrate (NEW COLUMN)
            abr = fmt.get('abr', 0)
            if abr > 0:
                audio_text = f"{int(abr)}kbps"
                if fmt.get('asr'):
                    audio_text += f" @ {fmt['asr']}Hz"
            else:
                # Estimate from total bitrate
                tbr = fmt.get('tbr', 0)
                if tbr > 0:
                    estimated_abr = int(tbr * 0.1)  # Rough estimate
                    audio_text = f"~{estimated_abr}kbps (est.)"
                else:
                    audio_text = "Unknown"
            
            self.combined_table.setItem(row, 4, QTableWidgetItem(audio_text))
            
            # FPS
            self.combined_table.setItem(row, 5, QTableWidgetItem(f"{fmt['fps']}fps" if fmt['fps'] else 'N/A'))
            
            # Size
            self.combined_table.setItem(row, 6, QTableWidgetItem(self.format_filesize(fmt['filesize'])))
            
            self.combined_table.item(row, 0).setData(Qt.UserRole, fmt)


    def on_fetch_error(self, error: str):
        """Handle fetch error"""
        self.status_label.setText(f"❌ Error: {error}")
        self.status_label.setStyleSheet("""
            QLabel {
                background-color: #2a2a3e;
                border: 2px solid #ef4444;
                border-radius: 8px;
                padding: 10px;
                color: #ef4444;
                font-weight: bold;
            }
        """)
        self.progress_bar.setVisible(False)
        
        QMessageBox.critical(self, "Error", f"Failed to fetch formats:\n{error}")
    
    def download_selected_format(self):
        """Download video with selected format"""
        current_tab = self.format_tabs.currentIndex()
        
        if current_tab == 0:
            table = self.video_table
            format_type = "video"
        elif current_tab == 1:
            table = self.audio_table
            format_type = "audio"
        else:
            table = self.combined_table
            format_type = "combined"
        
        selected_rows = table.selectedIndexes()
        if not selected_rows:
            QMessageBox.warning(self, "Warning", "Please select a format first")
            return
        
        row = selected_rows[0].row()
        fmt = table.item(row, 0).data(Qt.UserRole)
        
        quality = fmt['quality_label']
        size = self.format_filesize(fmt['filesize'])
        msg = f"Download in {quality} ({fmt['ext'].upper()})?\nEstimated size: {size}"
        
        reply = QMessageBox.question(self, "Confirm Download", msg, 
                                     QMessageBox.Yes | QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            QMessageBox.information(self, "Download Started", 
                                  f"Custom format download feature will be added to main download queue.\n\n"
                                  f"Format: {quality} ({fmt['ext']})\n"
                                  f"Type: {format_type}")
            self.close()
    
    def closeEvent(self, event):
        """Clean up on close"""
        if self.fetcher:
            self.fetcher.stop()
        event.accept()
# ==================== MAIN APPLICATION ====================
class YouTubeDownloader(QMainWindow):
    """Main application window with enhanced settings and splash screen customization"""

    # Add these signals as class attributes
    status_signal = pyqtSignal(str)
    output_signal = pyqtSignal(str)
    progress_range_signal = pyqtSignal(tuple)
    progress_value_signal = pyqtSignal(int)
    tab_text_signal = pyqtSignal(str)
    close_tab_signal = pyqtSignal(int)
    log_message_signal = pyqtSignal(tuple)  # (message, level)    
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{VERSION} - by {AUTHOR}")
        self.setMinimumSize(1200, 800)
        
        # Initialize critical attributes FIRST to prevent AttributeError
        self.download_threads: List[VideoDownloader] = []
        
        self.videos: List[Dict] = []
        # Performance optimizations
        self.navigation_debouncer = NavigationDebouncer(delay_ms=200)
        self.thumbnail_cache = ThumbnailCache(max_size=500)

        self.download_queue: List[Tuple[Dict, int]] = []
        self.info_fetchers: List[InfoExtractor] = []
        self.current_view_index = 0
        self.playlist_count = 0
        self.last_clipboard = ""

        self.videos_per_page = 25  # Show 25 videos per page
        self.current_page = 0  # Start at page 0
        self.total_pages = 0

        self.status_signal.connect(self._update_status)
        self.output_signal.connect(self._update_output)
        self.progress_range_signal.connect(self._update_progress_range)
        self.progress_value_signal.connect(self._update_progress_value)
        self.tab_text_signal.connect(self._update_tab_text)
        self.close_tab_signal.connect(self._close_update_tab)
        self.log_message_signal.connect(self.console_log)       
        self.config = ConfigManager.load()
        

        
        self.thumbnail_downloader = ThumbnailDownloader()
        self.thumbnail_downloader.thumbnail_ready.connect(self.on_thumbnail_ready)
        self.thumbnail_downloader.start()
        
        self.init_ui()
        self.apply_custom_theme()
        self.apply_font_settings()
        self.setup_clipboard_monitoring()
        self.setup_system_tray()
        self.setup_shortcuts()
        
        self.statusBar().showMessage("Ready")

        QTimer.singleShot(2000, self.check_ytdlp_version)  # Check after 2 seconds
    
    def init_ui(self):
        """Initialize the main user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        self.create_menu_bar()
        self.create_toolbar()

        
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background-color: #1e1e2e;
            }
            QTabBar::tab {
                background: #2a2a3e;
                color: #cbd5e1;
                padding: 12px 24px;
                margin-right: 4px;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6366f1,
                    stop:1 #4f46e5
                );
                color: white;
            }
            QTabBar::tab:hover {
                background: #3f3f55;
            }
        """)
        
        self.create_console_tab()
        self.create_videos_tab()
        self.create_downloads_tab()
        #self.create_preview_tab()
        self.create_settings_tab()
        
        self.tabs.currentChanged.connect(self.on_tab_changed)
        main_layout.addWidget(self.tabs)
        
        self.statusbar = self.statusBar()
        self.statusbar.setStyleSheet("""
            QStatusBar {
                background-color: #2a2a3e;
                color: #cbd5e1;
                border-top: 2px solid #6366f1;
                padding: 5px;
            }
        """)
    
    def create_menu_bar(self):
        """Create modern menu bar"""
        menubar = self.menuBar()
        menubar.setStyleSheet("""
            QMenuBar {
                background-color: #2a2a3e;
                color: #f8fafc;
                padding: 5px;
            }
            QMenuBar::item:selected {
                background-color: #6366f1;
                border-radius: 4px;
            }
            QMenu {
                background-color: #2a2a3e;
                color: #f8fafc;
                border: 2px solid #3f3f55;
                border-radius: 8px;
            }
            QMenu::item:selected {
                background-color: #6366f1;
            }
        """)
        
        file_menu = menubar.addMenu("📁 File")
        file_menu.addAction("Open Folder", self.show_download_folder)
        file_menu.addAction("Export List", self.export_video_list)
        file_menu.addAction("Import List", self.import_video_list)
        file_menu.addAction("Export Settings", self.export_settings)
        file_menu.addAction("Import Settings", self.import_settings)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)
        
        tools_menu = menubar.addMenu("🔧 Tools")
        tools_menu.addAction("View Logs", self.show_logs)
        tools_menu.addAction("Clear Logs", self.clear_logs)
        tools_menu.addAction("🗑️ Clear Thumbnail Cache", self.clear_thumbnail_cache)  # NEW
        tools_menu.addAction("Update yt-dlp", self.update_ytdlp)
        tools_menu.addAction("Import Cookies", self.import_cookies)
        tools_menu.addAction("Test Proxy", self.test_proxy)
        
        view_menu = menubar.addMenu("👁️ View")
        view_menu.addAction("Toggle Theme", self.toggle_theme)
        view_menu.addAction("Minimize to Tray", self.minimize_to_tray)
        
        help_menu = menubar.addMenu("❓ Help")
        help_menu.addAction("Documentation", lambda: QDesktopServices.openUrl(QUrl("https://github.com/yt-dlp/yt-dlp")))
        help_menu.addAction("Report Issue", lambda: QDesktopServices.openUrl(QUrl("https://github.com/yt-dlp/yt-dlp/issues")))
        help_menu.addAction("About", self.show_about)


    def update_quality_selectors(self, formats: Dict):
        """Update quality selectors with detected formats"""
        # Clear existing items
        self.quality_selector.clear()
        self.audio_selector.clear()

        # Populate video qualities
        for height in formats['video']:
            self.quality_selector.addItem(f"mp4:{height}")
            if height >= 720:
                self.quality_selector.addItem(f"webm:{height}")

        # Populate audio qualities
        for abr in formats['audio']:
            self.audio_selector.addItem(str(abr))

        # Set defaults
        if "mp4:720" in [self.quality_selector.itemText(i) for i in range(self.quality_selector.count())]:
            self.quality_selector.setCurrentText("mp4:720")

        if "128" in [self.audio_selector.itemText(i) for i in range(self.audio_selector.count())]:
            self.audio_selector.setCurrentText("128")

    def check_ytdlp_version(self):
        """Check if yt-dlp update is available (non-blocking)"""
        try:
            import yt_dlp
            current_version = yt_dlp.version.__version__
            
            # Check latest version from PyPI (quick API call)
            response = requests.get('https://pypi.org/pypi/yt-dlp/json', timeout=5)
            if response.status_code == 200:
                latest_version = response.json()['info']['version']
                
                if current_version != latest_version:
                    self.console_log(f"⚠️ yt-dlp update available: {current_version} → {latest_version}", "warning")
                    
                    reply = QMessageBox.question(
                        self,
                        "Update Available",
                        f"A new version of yt-dlp is available!\n\n"
                        f"Current: {current_version}\n"
                        f"Latest: {latest_version}\n\n"
                        f"Update now?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    
                    if reply == QMessageBox.Yes:
                        self.update_ytdlp()
                else:
                    self.console_log(f"✅ yt-dlp is up to date (v{current_version})", "success")
        except Exception as e:
            logger.debug(f"Version check failed (non-critical): {e}")
        
    
    def create_toolbar(self):
        """Create modern toolbar"""
        toolbar = QToolBar()
        toolbar.setStyleSheet("""
            QToolBar {
                background-color: #2a2a3e;
                border-bottom: 2px solid #3f3f55;
                padding: 8px;
                spacing: 10px;
            }
        """)
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(24, 24))
        
        self.addToolBar(toolbar)
    
    def create_console_tab(self):
        """Create console output tab for logs"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        controls_layout = QHBoxLayout()
        clear_console_btn = ModernButton("🗑️ Clear Console")
        clear_console_btn.clicked.connect(self.clear_console)
        export_logs_btn = ModernButton("💾 Export Logs")
        export_logs_btn.clicked.connect(self.export_logs)
        auto_scroll_check = QCheckBox("Auto Scroll")
        auto_scroll_check.setChecked(True)
        auto_scroll_check.setStyleSheet("color: #f8fafc; font-weight: bold;")
        controls_layout.addWidget(clear_console_btn)
        controls_layout.addWidget(export_logs_btn)
        controls_layout.addStretch()
        controls_layout.addWidget(auto_scroll_check)
        layout.addLayout(controls_layout)
        
        self.console_output = QTextEdit()
        self.console_output.setReadOnly(True)
        self.console_output.setStyleSheet("""
            QTextEdit {
                background-color: #0a0a0a;
                border: 2px solid #3f3f55;
                border-radius: 12px;
                padding: 15px;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: 12px;
            }
        """)
        self.console_output.append("=== Console Ready ===")
        layout.addWidget(self.console_output)
        
        scroll = QScrollArea()
        scroll.setWidget(tab)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.tabs.addTab(scroll, "💻 Console")
    
    def create_videos_tab(self):
        """Create videos management tab"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 10, 15, 10)
        
        url_group = QGroupBox("📺 Video URL")
        url_group.setStyleSheet(self.get_groupbox_style())
        url_layout = QVBoxLayout(url_group)
        
        url_input_layout = QHBoxLayout()
        self.url_input = ModernLineEdit("Enter YouTube URL (Video/Playlist/Shorts)")
        self.url_input.returnPressed.connect(self.fetch_url)
        
        fetch_btn = ModernButton("🔍 Fetch", "search")
        fetch_btn.clicked.connect(self.fetch_url)
        
        batch_btn = ModernButton("📋 Batch Import", "import")
        batch_btn.clicked.connect(self.batch_import_urls)
        
        url_input_layout.addWidget(self.url_input, 3)
        url_input_layout.addWidget(fetch_btn, 1)
        
        url_input_layout.addWidget(batch_btn, 1)
        url_layout.addLayout(url_input_layout)
        
        layout.addWidget(url_group)

        debug_btn = ModernButton("🐛 Debug Test")
        debug_btn.clicked.connect(self.debug_test)
        url_input_layout.addWidget(debug_btn)
        
        preview_group = QGroupBox("🎬 Video Preview & Controls")
        preview_group.setStyleSheet(self.get_groupbox_style())
        preview_layout = QHBoxLayout(preview_group)
        
        thumb_container = QVBoxLayout()
        self.thumb_viewer = QLabel()
        self.thumb_viewer.setFixedSize(320, 180)
        self.thumb_viewer.setAlignment(Qt.AlignCenter)
        self.thumb_viewer.setStyleSheet("""
            QLabel {
                background-color: #1e1e2e;
                border: 2px solid #3f3f55;
                border-radius: 12px;
            }
        """)
        thumb_container.addWidget(self.thumb_viewer)
        
        thumb_nav = QHBoxLayout()
        self.thumb_prev = ModernButton("◀ Prev")
        self.thumb_prev.clicked.connect(self.prev_video)
        self.video_counter = QLabel("0 / 0")
        self.video_counter.setAlignment(Qt.AlignCenter)
        self.video_counter.setStyleSheet("color: #f8fafc; font-weight: bold; font-size: 14px;")
        self.thumb_next = ModernButton("Next ▶")
        self.thumb_next.clicked.connect(self.next_video)
        thumb_nav.addWidget(self.thumb_prev)
        thumb_nav.addWidget(self.video_counter)
        thumb_nav.addWidget(self.thumb_next)
        thumb_container.addLayout(thumb_nav)
        
        preview_layout.addLayout(thumb_container, 1)
        
        controls_layout = QVBoxLayout()
        
        download_all_btn = ModernButton("⬇️ Download All")
        download_all_btn.clicked.connect(lambda: self.download_by_range(0, len(self.videos)))
        controls_layout.addWidget(download_all_btn)
        
        download_selected_btn = ModernButton("✅ Download Selected")
        download_selected_btn.clicked.connect(self.download_selected)
        controls_layout.addWidget(download_selected_btn)
        
        range_layout = QHBoxLayout()
        range_layout.addWidget(QLabel("Range:"))
        self.range_start = QSpinBox()
        self.range_start.setMinimum(1)
        self.range_start.setValue(1)
        self.range_start.setStyleSheet(self.get_spinbox_style())
        self.range_end = QSpinBox()
        self.range_end.setMinimum(1)
        self.range_end.setValue(1)
        self.range_end.setStyleSheet(self.get_spinbox_style())
        download_range_btn = ModernButton("⬇️ Range")
        download_range_btn.clicked.connect(self.download_range)
        range_layout.addWidget(self.range_start)
        range_layout.addWidget(QLabel("-"))
        range_layout.addWidget(self.range_end)
        range_layout.addWidget(download_range_btn)
        controls_layout.addLayout(range_layout)
        
        preview_layout.addLayout(controls_layout, 1)
        layout.addWidget(preview_group)
        
        settings_group = QGroupBox("⚙️ Download Settings")
        settings_group.setStyleSheet(self.get_groupbox_style())
        settings_layout = QGridLayout(settings_group)
        
        # Output folder
        settings_layout.addWidget(QLabel("📁 Output Folder:"), 0, 0)
        self.folder_input = ModernLineEdit(self.config["output_folder"])
        settings_layout.addWidget(self.folder_input, 0, 1, 1, 2)
        browse_btn = ModernButton("Browse", "folder")
        browse_btn.clicked.connect(self.browse_folder)
        settings_layout.addWidget(browse_btn, 0, 3)
        
        # Video Quality Row
        settings_layout.addWidget(QLabel("🎥 Video Quality:"), 1, 0)
        self.quality_selector = ModernComboBox()
        self.quality_selector.addItems([
            "mp4:144", "mp4:240", "mp4:360", "mp4:480", 
            "mp4:720", "mp4:1080", "mp4:1440", "mp4:2160",
            "webm:720", "webm:1080", "webm:1440", "webm:2160"
        ])
        self.quality_selector.setCurrentText(self.config["quality"])
        settings_layout.addWidget(self.quality_selector, 1, 1)
        
        # Custom Video Quality Checkbox
        self.custom_video_quality_check = QCheckBox("Custom Quality")
        self.custom_video_quality_check.setStyleSheet("color: #f8fafc; font-weight: bold;")
        self.custom_video_quality_check.stateChanged.connect(self.on_custom_video_quality_changed)
        settings_layout.addWidget(self.custom_video_quality_check, 1, 2)
        
        # Custom Video Quality Input
        self.custom_video_quality_input = QLineEdit()
        self.custom_video_quality_input.setPlaceholderText("e.g., 720")
        self.custom_video_quality_input.setStyleSheet("""
            QLineEdit {
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        self.custom_video_quality_input.setVisible(False)
        settings_layout.addWidget(self.custom_video_quality_input, 1, 3)
        
        # Audio Quality Row
        settings_layout.addWidget(QLabel("🎵 Audio Quality:"), 2, 0)
        self.audio_selector = ModernComboBox()
        self.audio_selector.addItems(["64", "96", "128", "192", "256", "320"])
        self.audio_selector.setCurrentText(self.config["audio_quality"])
        settings_layout.addWidget(self.audio_selector, 2, 1)
        
        # Custom Audio Quality Checkbox
        self.custom_audio_quality_check = QCheckBox("Custom Quality")
        self.custom_audio_quality_check.setStyleSheet("color: #f8fafc; font-weight: bold;")
        self.custom_audio_quality_check.stateChanged.connect(self.on_custom_audio_quality_changed)
        settings_layout.addWidget(self.custom_audio_quality_check, 2, 2)
        
        # Custom Audio Quality Input
        self.custom_audio_quality_input = QLineEdit()
        self.custom_audio_quality_input.setPlaceholderText("e.g., 128")
        self.custom_audio_quality_input.setStyleSheet("""
            QLineEdit {
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        self.custom_audio_quality_input.setVisible(False)
        settings_layout.addWidget(self.custom_audio_quality_input, 2, 3)
        
        # FPS Row
        settings_layout.addWidget(QLabel("🎞️ Video FPS:"), 3, 0)
        
        fps_layout = QHBoxLayout()
        
        self.fps_input = QSpinBox()
        self.fps_input.setRange(24, 144)
        self.fps_input.setValue(60)
        self.fps_input.setSingleStep(6)
        self.fps_input.setSuffix(" fps")
        self.fps_input.setStyleSheet(self.get_spinbox_style())
        self.fps_input.setEnabled(False)
        fps_layout.addWidget(self.fps_input)
        
        fps_presets_label = QLabel("Quick:")
        fps_presets_label.setStyleSheet("color: #cbd5e1; font-size: 11px;")
        fps_layout.addWidget(fps_presets_label)
        
        self.fps_preset_buttons = []
        for fps_value in [24, 30, 60, 120]:
            fps_btn = QPushButton(f"{fps_value}")
            fps_btn.setFixedSize(40, 25)
            fps_btn.setStyleSheet("""
                QPushButton {
                    background-color: #3f3f55;
                    color: #f8fafc;
                    border: 1px solid #6366f1;
                    border-radius: 4px;
                    font-size: 10px;
                }
                QPushButton:hover {
                    background-color: #6366f1;
                }
            """)
            fps_btn.clicked.connect(lambda checked, val=fps_value: self.fps_input.setValue(val))
            fps_btn.setEnabled(False)
            self.fps_preset_buttons.append(fps_btn)
            fps_layout.addWidget(fps_btn)
        
        fps_layout.addStretch()
        
        fps_info = QLabel("ℹ️")
        fps_info.setStyleSheet("color: #6366f1; font-size: 16px;")
        fps_info.setToolTip(
            "Common FPS values:\n"
            "• 24fps - Cinema standard\n"
            "• 30fps - Standard video\n"
            "• 60fps - Smooth motion (gaming, sports)\n"
            "• 120fps - High refresh rate\n"
            "• 144fps - Ultra high refresh\n\n"
            "Higher FPS = larger file size"
        )
        fps_layout.addWidget(fps_info)
        
        settings_layout.addLayout(fps_layout, 3, 1, 1, 3)
        
        # Mode Checkboxes Row
        self.audio_only = QCheckBox("Audio Only")
        self.audio_only.setStyleSheet("color: #f8fafc; font-weight: bold;")
        self.audio_only.stateChanged.connect(self.on_mode_changed)
        settings_layout.addWidget(self.audio_only, 4, 0)
        
        self.video_only = QCheckBox("Video Only")
        self.video_only.setStyleSheet("color: #f8fafc; font-weight: bold;")
        self.video_only.stateChanged.connect(self.on_mode_changed)
        settings_layout.addWidget(self.video_only, 4, 1)
        
        layout.addWidget(settings_group)

        # ✅ NEW: Videos list header with pagination
        videos_header_layout = QHBoxLayout()

        videos_label = QLabel("📹 Video List")
        videos_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #6366f1; padding: 5px 0;")
        videos_header_layout.addWidget(videos_label)

        videos_header_layout.addStretch()

        # Pagination label
        self.pagination_label = QLabel("Showing 0-0 of 0 videos | Page 0/0")
        self.pagination_label.setStyleSheet("color: #cbd5e1; font-weight: bold; font-size: 12px;")
        videos_header_layout.addWidget(self.pagination_label)

        layout.addLayout(videos_header_layout)

        # ✅ NEW: Pagination controls
        pagination_layout = QHBoxLayout()

        self.first_page_btn = ModernButton("⏮️ First")
        self.first_page_btn.clicked.connect(self.go_to_first_page)
        self.first_page_btn.setMaximumWidth(80)
        pagination_layout.addWidget(self.first_page_btn)

        self.prev_page_btn = ModernButton("◀️ Prev")
        self.prev_page_btn.clicked.connect(self.go_to_prev_page)
        self.prev_page_btn.setMaximumWidth(80)
        pagination_layout.addWidget(self.prev_page_btn)

        jump_page_btn = ModernButton("🔢 Jump to Page")
        jump_page_btn.clicked.connect(self.jump_to_page)
        jump_page_btn.setMaximumWidth(120)
        pagination_layout.addWidget(jump_page_btn)

        self.next_page_btn = ModernButton("Next ▶️")
        self.next_page_btn.clicked.connect(self.go_to_next_page)
        self.next_page_btn.setMaximumWidth(80)
        pagination_layout.addWidget(self.next_page_btn)

        self.last_page_btn = ModernButton("Last ⏭️")
        self.last_page_btn.clicked.connect(self.go_to_last_page)
        self.last_page_btn.setMaximumWidth(80)
        pagination_layout.addWidget(self.last_page_btn)

        pagination_layout.addStretch()

        # Per-page selector
        pagination_layout.addWidget(QLabel("Videos per page:"))
        self.per_page_combo = ModernComboBox()
        self.per_page_combo.addItems(["10", "25", "50", "100", "250"])
        self.per_page_combo.setCurrentText("25")
        self.per_page_combo.setMaximumWidth(80)
        self.per_page_combo.currentTextChanged.connect(self.change_videos_per_page)
        pagination_layout.addWidget(self.per_page_combo)

        layout.addLayout(pagination_layout)
        
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("🔍 Search:"))
        self.search_input = ModernLineEdit("Search videos...")
        self.search_input.textChanged.connect(self.update_videos_table)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)
        
        self.videos_table = ModernTableWidget(0, 7)
        self.videos_table.setHorizontalHeaderLabels([
            "Index", "Title", "Playlist", "Duration", "Size", "Status", "Notes"
        ])
        self.videos_table.setColumnWidth(0, 60)
        self.videos_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.videos_table.setColumnWidth(2, 150)
        self.videos_table.setColumnWidth(3, 80)
        self.videos_table.setColumnWidth(4, 80)
        self.videos_table.setColumnWidth(5, 100)
        self.videos_table.setColumnWidth(6, 150)
        self.videos_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.videos_table.customContextMenuRequested.connect(self.show_video_context_menu)
        
        self.videos_table.setMinimumHeight(300)
        
        layout.addWidget(self.videos_table, 1) 
        
        scroll = QScrollArea()
        scroll.setWidget(tab)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.tabs.addTab(scroll, "📹 Videos")

    def on_custom_video_quality_changed(self, state):
        """Handle custom video quality checkbox state change"""
        is_checked = (state == Qt.Checked)
        
        # Show/hide custom input and FPS
        self.custom_video_quality_input.setVisible(is_checked)
        self.fps_input.setEnabled(is_checked)
        
        # Enable/disable FPS preset buttons
        if hasattr(self, 'fps_preset_buttons'):
            for btn in self.fps_preset_buttons:
                btn.setEnabled(is_checked)
        
        # Show/hide dropdown
        self.quality_selector.setVisible(not is_checked)
        
        if is_checked:
            # Log with current FPS value
            current_fps = self.fps_input.value()
            self.console_log(f"✅ Custom video quality enabled (FPS: {current_fps})", "info")
        else:
            self.console_log("📺 Using standard video quality presets", "info")


    def debug_test(self):
        """Quick debug test"""
        self.console_log("🐛 DEBUG: Manually adding test video", "info")
        test_video = {
            'id': 'test123',
            'title': 'TEST VIDEO - If you see this, video adding works',
            'thumbnail': 'https://i.ytimg.com/vi/dQw4w9WgXcQ/mqdefault.jpg',
            'url': 'https://youtube.com/watch?v=test',
            'size': 0,
            'duration': 180,
            'views': 0,
            'likes': 0,
            'upload_date': '',
            'channel': 'Test Channel',
            'description': '',
            'tags': [],
            'category': '',
            'comment_count': 0,
            'playlist_index': 1,
            'playlist_title': 'Test Playlist',
            'notes': 'This is a debug test'
        }
        self.videos.append(test_video)
        self.update_videos_table()
        self.console_log(f"✅ Test video added. Total: {len(self.videos)}", "success")        

    def validate_fps_value(self, fps: int) -> bool:
        """Validate FPS value is reasonable"""
        common_fps = [24, 25, 30, 48, 50, 60, 120, 144]
        
        if fps in common_fps:
            return True
        
        if 24 <= fps <= 144:
            # Warn but allow
            self.console_log(f"⚠️ Unusual FPS value: {fps} (common: 24, 30, 60, 120)", "warning")
            return True
        else:
            self.console_log(f"❌ Invalid FPS: {fps} (must be 24-144)", "error")
            return False            
    
    def on_custom_audio_quality_changed(self, state):
        """Handle custom audio quality checkbox state change"""
        is_checked = (state == Qt.Checked)
        
        # Show/hide custom input
        self.custom_audio_quality_input.setVisible(is_checked)
        
        # Show/hide dropdown
        self.audio_selector.setVisible(not is_checked)
        
        if is_checked:
            self.console_log("✅ Custom audio quality enabled", "info")
        else:
            self.console_log("🎵 Using standard audio quality presets", "info")
    
    def on_mode_changed(self):
        """Handle audio_only or video_only checkbox changes"""
        # Just log the change
        if self.audio_only.isChecked():
            self.console_log("🎵 Audio-only mode enabled", "info")
        elif self.video_only.isChecked():
            self.console_log("🎥 Video-only mode enabled", "info")
        else:
            self.console_log("🎬 Standard mode (video + audio)", "info")
    
    def get_custom_video_quality(self) -> Optional[str]:
        """Get custom video quality with STRICT validation to match input EXACTLY"""
        if self.custom_video_quality_check.isChecked():
            custom_value = self.custom_video_quality_input.text().strip()
            if custom_value:
                try:
                    quality = int(custom_value)
                    if 144 <= quality <= 2160:
                        # ✅ FIX: Read actual FPS value from spinbox
                        fps = self.fps_input.value()
                        
                        # ✅ CRITICAL: Force EXACT quality matching (no fallback to lower)
                        # Format: bestvideo[height=2160][fps<=60]/best[height=2160]/bestvideo[height<=2160]
                        # This tells yt-dlp: "Give me EXACTLY 2160p, or best available at 2160p, or fail"
                        return f"mp4:{quality}:{fps}"
                    else:
                        self.console_log("⚠️ Invalid quality range (144-2160)", "warning")
                        return None
                except ValueError:
                    self.console_log("⚠️ Invalid custom quality value", "warning")
                    return None
            else:
                self.console_log("⚠️ Custom quality field is empty", "warning")
                return None
        else:
            # Return dropdown value without FPS
            return self.quality_selector.currentText()
    
    def get_custom_audio_quality(self) -> Optional[str]:
        """Get custom audio quality if enabled, otherwise return dropdown value"""
        if self.custom_audio_quality_check.isChecked():
            custom_value = self.custom_audio_quality_input.text().strip()
            if custom_value:
                try:
                    quality = int(custom_value)
                    if 32 <= quality <= 320:
                        return str(quality)
                    else:
                        self.console_log("⚠️ Invalid audio quality range (32-320)", "warning")
                        return None
                except ValueError:
                    self.console_log("⚠️ Invalid custom audio quality value", "warning")
                    return None
            else:
                self.console_log("⚠️ Custom audio quality field is empty", "warning")
                return None
        else:
            return self.audio_selector.currentText()    


    
    def create_downloads_tab(self):
        """Create downloads monitoring tab"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        controls_group = QGroupBox("🎮 Download Controls")
        controls_group.setStyleSheet(self.get_groupbox_style())
        controls_layout = QHBoxLayout(controls_group)
        
        pause_all_btn = ModernButton("⏸️ Pause All")
        pause_all_btn.clicked.connect(self.pause_all_downloads)
        controls_layout.addWidget(pause_all_btn)
        
        resume_all_btn = ModernButton("▶️ Resume All")
        resume_all_btn.clicked.connect(self.resume_all_downloads)
        controls_layout.addWidget(resume_all_btn)
        
        priority_btn = ModernButton("⚡ Priority")
        priority_btn.clicked.connect(self.set_priority_download)
        controls_layout.addWidget(priority_btn)
        
        move_up_btn = ModernButton("⬆️ Move Up")
        move_up_btn.clicked.connect(self.move_download_up)
        controls_layout.addWidget(move_up_btn)
        
        move_down_btn = ModernButton("⬇️ Move Down")
        move_down_btn.clicked.connect(self.move_download_down)
        controls_layout.addWidget(move_down_btn)
        
        clear_all_btn = ModernButton("🗑️ Clear All")
        clear_all_btn.clicked.connect(self.clear_all_downloads)
        controls_layout.addWidget(clear_all_btn)
        
        layout.addWidget(controls_group)
        
        self.downloads_table = ModernTableWidget(0, 7)
        self.downloads_table.setHorizontalHeaderLabels([
            "Index", "Title", "Progress", "Speed", "ETA", "Status", "Animation"
        ])
        self.downloads_table.setColumnWidth(0, 60)
        self.downloads_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.downloads_table.setColumnWidth(2, 120)
        self.downloads_table.setColumnWidth(3, 100)
        self.downloads_table.setColumnWidth(4, 80)
        self.downloads_table.setColumnWidth(5, 100)
        self.downloads_table.setColumnWidth(6, 60)
        self.downloads_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.downloads_table.customContextMenuRequested.connect(self.show_download_context_menu)
        layout.addWidget(self.downloads_table)
        
        scroll = QScrollArea()
        scroll.setWidget(tab)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.tabs.addTab(scroll, "⬇️ Downloads")
    

    def create_settings_tab(self):
        """Create enhanced settings configuration tab"""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Appearance settings
        appearance_group = QGroupBox("🎨 Appearance & Theme")
        appearance_group.setStyleSheet(self.get_groupbox_style())
        appearance_layout = QGridLayout(appearance_group)
        
        appearance_layout.addWidget(QLabel("Theme:"), 0, 0)
        theme_layout = QHBoxLayout()
        dark_btn = ModernButton("🌙 Dark")
        dark_btn.clicked.connect(lambda: self.apply_theme("dark"))
        light_btn = ModernButton("☀️ Light")
        light_btn.clicked.connect(lambda: self.apply_theme("light"))
        theme_layout.addWidget(dark_btn)
        theme_layout.addWidget(light_btn)
        appearance_layout.addLayout(theme_layout, 0, 1, 1, 3)
        
        appearance_layout.addWidget(QLabel("Accent Color:"), 1, 0)
        self.accent_color_btn = ModernButton("🎨 Choose Color")
        self.accent_color_btn.clicked.connect(self.choose_accent_color)
        appearance_layout.addWidget(self.accent_color_btn, 1, 1)
        
        self.accent_color_preview = QLabel()
        self.accent_color_preview.setFixedSize(80, 30)
        self.accent_color_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self.config.get('custom_accent_color', '#6366f1')};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        appearance_layout.addWidget(self.accent_color_preview, 1, 2)
        
        appearance_layout.addWidget(QLabel("Background Gradient:"), 2, 0)
        self.gradient_type_combo = ModernComboBox()
        self.gradient_type_combo.addItems(["Linear", "Radial"])
        self.gradient_type_combo.setCurrentText(self.config.get("gradient_type", "linear").title())
        appearance_layout.addWidget(self.gradient_type_combo, 2, 1)
        
        appearance_layout.addWidget(QLabel("Gradient Color 1:"), 3, 0)
        self.grad_color1_btn = ModernButton("🎨 Choose")
        self.grad_color1_btn.clicked.connect(lambda: self.choose_gradient_color(1))
        appearance_layout.addWidget(self.grad_color1_btn, 3, 1)
        
        self.grad_color1_preview = QLabel()
        self.grad_color1_preview.setFixedSize(80, 30)
        self.grad_color1_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self.config.get('gradient_color1', '#1e1e2e')};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        appearance_layout.addWidget(self.grad_color1_preview, 3, 2)
        
        appearance_layout.addWidget(QLabel("Gradient Color 2:"), 4, 0)
        self.grad_color2_btn = ModernButton("🎨 Choose")
        self.grad_color2_btn.clicked.connect(lambda: self.choose_gradient_color(2))
        appearance_layout.addWidget(self.grad_color2_btn, 4, 1)
        
        self.grad_color2_preview = QLabel()
        self.grad_color2_preview.setFixedSize(80, 30)
        self.grad_color2_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self.config.get('gradient_color2', '#2a2a3e')};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        appearance_layout.addWidget(self.grad_color2_preview, 4, 2)
        
        appearance_layout.addWidget(QLabel("Font:"), 5, 0)
        self.font_selector = QFontComboBox()
        self.font_selector.setCurrentFont(QFont(self.config["font"]))
        self.font_selector.currentFontChanged.connect(self.on_font_changed)
        self.font_selector.setStyleSheet("""
            QFontComboBox {
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        appearance_layout.addWidget(self.font_selector, 5, 1)
        
        appearance_layout.addWidget(QLabel("Font Size:"), 5, 2)
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(8, 20)
        self.font_size_spin.setValue(self.config["font_size"])
        self.font_size_spin.valueChanged.connect(self.on_font_size_changed)
        self.font_size_spin.setStyleSheet(self.get_spinbox_style())
        appearance_layout.addWidget(self.font_size_spin, 5, 3)
        
        layout.addWidget(appearance_group)
        
        # ENHANCED: Splash screen customization
        splash_group = QGroupBox("🚀 Splash Screen Customization")
        splash_group.setStyleSheet(self.get_groupbox_style())
        splash_layout = QGridLayout(splash_group)

        # Duration selector
        splash_layout.addWidget(QLabel("Duration (seconds):"), 0, 0)
        self.splash_duration_spin = QDoubleSpinBox()
        self.splash_duration_spin.setDecimals(1)  # Allow one decimal place (e.g., 2.5)
        self.splash_duration_spin.setSingleStep(0.1)  # Step by 0.1 seconds

        self.splash_duration_spin.setRange(1, 10)
        self.splash_duration_spin.setValue(self.config.get('splash_duration', 3))
        self.splash_duration_spin.setStyleSheet(self.get_spinbox_style())
        splash_layout.addWidget(self.splash_duration_spin, 0, 1)

        # Media type selector
        splash_layout.addWidget(QLabel("Media Type:"), 0, 2)
        self.splash_media_type = ModernComboBox()
        self.splash_media_type.addItems(["Gradient", "Image", "GIF", "MP4 Video"])
        self.splash_media_type.currentTextChanged.connect(self.on_splash_media_type_changed)
        splash_layout.addWidget(self.splash_media_type, 0, 3)

        # Image/GIF/Video selection
        splash_layout.addWidget(QLabel("Media File:"), 1, 0)
        self.splash_bg_btn = ModernButton("🖼️ Choose & Crop")
        self.splash_bg_btn.clicked.connect(self.choose_splash_background_with_crop)
        splash_layout.addWidget(self.splash_bg_btn, 1, 1)

        self.clear_splash_bg_btn = ModernButton("✖ Clear")
        self.clear_splash_bg_btn.clicked.connect(self.clear_splash_background)
        splash_layout.addWidget(self.clear_splash_bg_btn, 1, 2)

        # Preview
        self.splash_preview_label = QLabel()
        self.splash_preview_label.setFixedSize(250, 150)
        self.splash_preview_label.setAlignment(Qt.AlignCenter)
        self.splash_preview_label.setStyleSheet("""
            QLabel {
                border: 2px solid #3f3f55;
                border-radius: 8px;
                background-color: #1e1e2e;
            }
        """)
        splash_layout.addWidget(self.splash_preview_label, 1, 3, 5, 1)
        self.update_splash_preview()

        # Dimensions
        splash_layout.addWidget(QLabel("Splash Width:"), 2, 0)
        self.splash_width_spin = QSpinBox()
        self.splash_width_spin.setRange(300, 1200)
        self.splash_width_spin.setValue(self.config.get('splash_width', 500))
        self.splash_width_spin.setStyleSheet(self.get_spinbox_style())
        splash_layout.addWidget(self.splash_width_spin, 2, 1)

        splash_layout.addWidget(QLabel("Splash Height:"), 2, 2)
        self.splash_height_spin = QSpinBox()
        self.splash_height_spin.setRange(200, 800)
        self.splash_height_spin.setValue(self.config.get('splash_height', 300))
        self.splash_height_spin.setStyleSheet(self.get_spinbox_style())
        splash_layout.addWidget(self.splash_height_spin, 2, 3)

        # Background color
        splash_layout.addWidget(QLabel("Background Color:"), 3, 0)
        self.splash_color_btn = ModernButton("🎨 Choose Color")
        self.splash_color_btn.clicked.connect(self.choose_splash_color)
        splash_layout.addWidget(self.splash_color_btn, 3, 1)

        self.splash_color_preview = QLabel()
        self.splash_color_preview.setFixedSize(80, 30)
        self.splash_color_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self.config.get('splash_bg_color', '#1e1e2e')};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        splash_layout.addWidget(self.splash_color_preview, 3, 2)

        # Font settings
        splash_layout.addWidget(QLabel("Font:"), 4, 0)
        self.splash_font_combo = QFontComboBox()
        self.splash_font_combo.setCurrentFont(QFont(self.config.get('splash_font', 'Segoe UI')))
        self.splash_font_combo.setStyleSheet("""
            QFontComboBox {
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        splash_layout.addWidget(self.splash_font_combo, 4, 1)

        splash_layout.addWidget(QLabel("Font Size:"), 4, 2)
        self.splash_font_size_spin = QSpinBox()
        self.splash_font_size_spin.setRange(8, 32)
        self.splash_font_size_spin.setValue(self.config.get('splash_font_size', 14))
        self.splash_font_size_spin.setStyleSheet(self.get_spinbox_style())
        splash_layout.addWidget(self.splash_font_size_spin, 4, 3)

        # Text colors
        splash_layout.addWidget(QLabel("Title Color:"), 5, 0)
        self.splash_title_color_btn = ModernButton("🎨 Choose")
        self.splash_title_color_btn.clicked.connect(self.choose_splash_title_color)
        splash_layout.addWidget(self.splash_title_color_btn, 5, 1)

        self.splash_title_color_preview = QLabel()
        self.splash_title_color_preview.setFixedSize(80, 30)
        self.splash_title_color_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self.config.get('splash_title_color', '#ffffff')};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        splash_layout.addWidget(self.splash_title_color_preview, 5, 2)

        splash_layout.addWidget(QLabel("Text Color:"), 6, 0)
        self.splash_text_color_btn = ModernButton("🎨 Choose")
        self.splash_text_color_btn.clicked.connect(self.choose_splash_text_color)
        splash_layout.addWidget(self.splash_text_color_btn, 6, 1)

        self.splash_text_color_preview = QLabel()
        self.splash_text_color_preview.setFixedSize(80, 30)
        self.splash_text_color_preview.setStyleSheet(f"""
            QLabel {{
                background-color: {self.config.get('splash_text_color', '#cbd5e1')};
                border: 2px solid #3f3f55;
                border-radius: 6px;
            }}
        """)
        splash_layout.addWidget(self.splash_text_color_preview, 6, 2)

        # Overlay toggle
        self.splash_overlay_check = QCheckBox("Enable Dark Overlay on Media")
        self.splash_overlay_check.setChecked(self.config.get('splash_overlay_enabled', True))
        self.splash_overlay_check.setStyleSheet("color: #f8fafc; font-weight: bold;")
        self.splash_overlay_check.stateChanged.connect(self.on_splash_overlay_changed)
        splash_layout.addWidget(self.splash_overlay_check, 7, 0, 1, 4)

        # Info label
        splash_info = QLabel("ℹ️ MP4 videos support audio playback • Duration: time before main window appears")
        splash_info.setStyleSheet("color: #94a3b8; font-size: 11px; font-style: italic;")
        splash_info.setWordWrap(True)
        splash_layout.addWidget(splash_info, 8, 0, 1, 4)

        layout.addWidget(splash_group)
        
        # Network settings
        network_group = QGroupBox("🌐 Network")
        network_group.setStyleSheet(self.get_groupbox_style())
        network_layout = QGridLayout(network_group)
        
        network_layout.addWidget(QLabel("Proxy:"), 0, 0)
        self.proxy_input = ModernLineEdit("http://proxy:port")
        self.proxy_input.setText(self.config.get("proxy", ""))
        network_layout.addWidget(self.proxy_input, 0, 1, 1, 2)
        test_proxy_btn = ModernButton("Test")
        test_proxy_btn.clicked.connect(self.test_proxy)
        network_layout.addWidget(test_proxy_btn, 0, 3)
        
        network_layout.addWidget(QLabel("Bandwidth Limit:"), 1, 0)
        self.bandwidth_slider = QSlider(Qt.Horizontal)
        self.bandwidth_slider.setRange(0, 100)
        self.bandwidth_slider.setValue(self.config.get("bandwidth_limit", 0) // 1024)
        self.bandwidth_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                border: none;
                height: 8px;
                background: #3f3f55;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #6366f1;
                border: none;
                width: 18px;
                height: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
        """)
        self.bandwidth_label = QLabel(f"{self.bandwidth_slider.value()} MB/s")
        self.bandwidth_label.setStyleSheet("color: #f8fafc; font-weight: bold;")
        self.bandwidth_slider.valueChanged.connect(self.update_bandwidth_label)
        network_layout.addWidget(self.bandwidth_slider, 1, 1, 1, 2)
        network_layout.addWidget(self.bandwidth_label, 1, 3)
        
        layout.addWidget(network_group)
        
        # Download settings
        download_group = QGroupBox("⚙️ Download")
        download_group.setStyleSheet(self.get_groupbox_style())
        download_layout = QGridLayout(download_group)
        
        self.auto_retry_check = QCheckBox("Auto Retry on Failure")
        self.auto_retry_check.setChecked(self.config.get("auto_retry", True))
        self.auto_retry_check.setStyleSheet("color: #f8fafc; font-weight: bold;")
        download_layout.addWidget(self.auto_retry_check, 0, 0)
        
        download_layout.addWidget(QLabel("Max Retries:"), 0, 1)
        self.max_retries_spin = QSpinBox()
        self.max_retries_spin.setRange(1, 10)
        self.max_retries_spin.setValue(self.config.get("max_retries", 3))
        self.max_retries_spin.setStyleSheet(self.get_spinbox_style())
        download_layout.addWidget(self.max_retries_spin, 0, 2)
        
        layout.addWidget(download_group)
        
        # Scheduler
        scheduler_group = QGroupBox("⏰ Scheduler")
        scheduler_group.setStyleSheet(self.get_groupbox_style())
        scheduler_layout = QHBoxLayout(scheduler_group)
        
        scheduler_layout.addWidget(QLabel("Schedule Start:"))
        self.schedule_time = QDateTimeEdit()
        self.schedule_time.setDateTime(datetime.now() + timedelta(hours=1))
        self.schedule_time.setStyleSheet("""
            QDateTimeEdit {
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """)
        scheduler_layout.addWidget(self.schedule_time)
        
        schedule_btn = ModernButton("⏰ Schedule Downloads")
        schedule_btn.clicked.connect(self.schedule_downloads)
        scheduler_layout.addWidget(schedule_btn)
        
        layout.addWidget(scheduler_group)
        
        # Language settings
        language_group = QGroupBox("🌍 Language")
        language_group.setStyleSheet(self.get_groupbox_style())
        language_layout = QHBoxLayout(language_group)
        
        language_layout.addWidget(QLabel("Language:"))
        self.language_selector = ModernComboBox()
        self.language_selector.addItems(["English", "Spanish", "French"])
        current_lang = self.config.get("language", "en")
        lang_map = {"en": "English", "es": "Spanish", "fr": "French"}
        self.language_selector.setCurrentText(lang_map.get(current_lang, "English"))
        language_layout.addWidget(self.language_selector)
        
        layout.addWidget(language_group)
        
        # Action buttons
        actions_layout = QHBoxLayout()
        save_btn = ModernButton("💾 Save Settings")
        save_btn.clicked.connect(self.save_settings)
        reset_btn = ModernButton("🔄 Reset to Defaults")
        reset_btn.clicked.connect(self.reset_settings)
        preview_splash_btn = ModernButton("👁️ Preview Splash Screen")
        preview_splash_btn.clicked.connect(self.preview_splash_screen)
        actions_layout.addWidget(save_btn)
        actions_layout.addWidget(reset_btn)
        actions_layout.addWidget(preview_splash_btn)
        layout.addLayout(actions_layout)
        
        layout.addStretch()
        
        scroll = QScrollArea()
        scroll.setWidget(tab)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.tabs.addTab(scroll, "⚙️ Settings")

   
    # ==================== ENHANCED SPLASH SCREEN METHODS ====================

    def on_splash_media_type_changed(self, media_type: str):
        """Handle splash media type change"""
        if media_type == "Gradient":
            self.splash_bg_btn.setText("🎨 Choose Colors")
            self.splash_bg_btn.clicked.disconnect()
            self.splash_bg_btn.clicked.connect(self.choose_gradient_color)
        elif media_type == "Image":
            self.splash_bg_btn.setText("🖼️ Choose & Crop Image")
            self.splash_bg_btn.clicked.disconnect()
            self.splash_bg_btn.clicked.connect(lambda: self.choose_splash_background_with_crop("image"))
        elif media_type == "GIF":
            self.splash_bg_btn.setText("🎬 Choose & Crop GIF")
            self.splash_bg_btn.clicked.disconnect()
            self.splash_bg_btn.clicked.connect(lambda: self.choose_splash_background_with_crop("gif"))
        elif media_type == "MP4 Video":
            self.splash_bg_btn.setText("🎥 Choose & Crop MP4")
            self.splash_bg_btn.clicked.disconnect()
            self.splash_bg_btn.clicked.connect(lambda: self.choose_splash_background_with_crop("mp4"))

    def choose_splash_background_with_crop(self, media_type: str = "auto"):
        """Choose splash background with media type"""
        if media_type == "auto":
            filters = "Images & Videos (*.png *.jpg *.jpeg *.bmp *.gif *.mp4 *.avi *.mov *.mkv)"
        elif media_type == "image":
            filters = "Images (*.png *.jpg *.jpeg *.bmp)"
        elif media_type == "gif":
            filters = "GIF Files (*.gif)"
        elif media_type == "mp4":
            filters = "Videos (*.mp4 *.avi *.mov *.mkv)"

        file_name, _ = QFileDialog.getOpenFileName(
            self, "Choose Splash Background", 
            "filters", 
        )

        if file_name:
            # Check if it's a video file
            is_video = file_name.lower().endswith(('.mp4', '.avi', '.mov', '.mkv'))

            if is_video:
                # ✅ NEW: Show cropper for videos too (extract first frame for preview)
                try:
                    # Check if ffmpeg is available
                    if not shutil.which('ffmpeg'):
                        local_ffmpeg = os.path.join(SCRIPT_DIR, "ffmpeg", "ffmpeg.exe")
                        if not os.path.exists(local_ffmpeg):
                            reply = QMessageBox.question(
                                self,
                                "ffmpeg Required",
                                "Video cropping requires ffmpeg.\n\n"
                                "Would you like to:\n"
                                "1. Install it automatically (recommended)\n"
                                "2. Continue without cropping\n\n"
                                "Choose Yes to install, No to skip cropping.",
                                QMessageBox.Yes | QMessageBox.No
                            )
                            
                            if reply == QMessageBox.Yes:
                                # Auto-install ffmpeg
                                self.console_log("Installing ffmpeg...", "info")
                                checker = DependencyChecker()
                                success, message = checker.install_ffmpeg()
                                
                                if not success:
                                    QMessageBox.warning(
                                        self,
                                        "Installation Failed",
                                        f"Could not install ffmpeg:\n{message}\n\n"
                                        "Video will be saved without cropping."
                                    )
                                    # Save without crop
                                    self.config['splash_video_path'] = file_name
                                    self.config['splash_bg_image'] = None
                                    self.config['splash_crop_data'] = None
                                    self.config['splash_overlay_enabled'] = False
                                    ConfigManager.save(self.config)
                                    self.console_log("Video saved without crop", "warning")
                                    return
                            else:
                                # Skip cropping
                                self.config['splash_video_path'] = file_name
                                self.config['splash_bg_image'] = None
                                self.config['splash_crop_data'] = None
                                self.config['splash_overlay_enabled'] = False
                                ConfigManager.save(self.config)
                                self.update_splash_preview()
                                self.console_log("Video saved without crop", "info")
                                return
                    
                    # Open cropper with video
                    self.console_log("Opening video cropper...", "info")
                    cropper = ImageCropperDialog(file_name, self)
                    
                    if cropper.exec_() == QDialog.Accepted:
                        crop_data = cropper.get_crop_data()
                        
                        if crop_data:
                            self.config['splash_video_path'] = file_name
                            self.config['splash_bg_image'] = None
                            self.config['splash_crop_data'] = crop_data
                            self.config['splash_overlay_enabled'] = False
                            self.splash_overlay_check.setChecked(False)
                            ConfigManager.save(self.config)
                            
                            self.update_splash_preview()
                            self.console_log(f"Splash video set with crop: {os.path.basename(file_name)}", "success")
                            self.console_log(f"Crop area: {crop_data['width']}x{crop_data['height']} at ({crop_data['x']}, {crop_data['y']})", "info")
                            
                            QMessageBox.information(
                                self, "Success",
                                f"Video splash configured!\n\n"
                                f"File: {os.path.basename(file_name)}\n"
                                f"Crop: {crop_data['width']}x{crop_data['height']}\n"
                                f"Overlay: Disabled\n\n"
                                f"Changes apply on next startup."
                            )
                        else:
                            self.console_log("Video crop cancelled - no crop data", "warning")
                    else:
                        self.console_log("Video cropper cancelled by user", "info")
                
                except Exception as e:
                    logger.error(f"Video crop error: {e}")
                    logger.error(traceback.format_exc())
                    
                    # Fallback: save without crop
                    reply = QMessageBox.question(
                        self,
                        "Crop Failed",
                        f"Could not open cropper for video:\n{str(e)}\n\n"
                        "Save video without cropping?",
                        QMessageBox.Yes | QMessageBox.No
                    )
                    
                    if reply == QMessageBox.Yes:
                        self.config['splash_video_path'] = file_name
                        self.config['splash_bg_image'] = None
                        self.config['splash_crop_data'] = None
                        self.config['splash_overlay_enabled'] = False
                        ConfigManager.save(self.config)
                        
                        self.update_splash_preview()
                        self.console_log(f"Video saved without crop: {os.path.basename(file_name)}", "warning")
            
            else:
                # For images/GIFs, use existing cropper
                cropper = ImageCropperDialog(file_name, self)
                if cropper.exec_() == QDialog.Accepted:
                    crop_data = cropper.get_crop_data()

                    if crop_data:
                        self.config['splash_bg_image'] = file_name
                        self.config['splash_video_path'] = None
                        self.config['splash_crop_data'] = crop_data
                        self.config['splash_overlay_enabled'] = False
                        self.splash_overlay_check.setChecked(False)
                        ConfigManager.save(self.config)

                        self.update_splash_preview()

                        self.console_log(f"Splash background set: {os.path.basename(file_name)}", "success")
                        self.console_log(f"Crop area: {crop_data['width']}x{crop_data['height']} at ({crop_data['x']}, {crop_data['y']})", "info")


    def clear_splash_background(self):
        """Clear splash background image"""
        self.config['splash_bg_image'] = None
        self.config['splash_crop_data'] = None
        # Re-enable overlay when image is cleared
        self.config['splash_overlay_enabled'] = True
        self.splash_overlay_check.setChecked(True)
        ConfigManager.save(self.config)
        
        self.update_splash_preview()
        self.console_log("Splash background cleared", "success")
        self.console_log("Overlay re-enabled", "info")
        QMessageBox.information(self, "Success", "Splash background cleared\nOverlay re-enabled")
    
    def update_splash_preview(self):
        """Update splash screen preview in settings (FIXED VERSION)"""
        if not hasattr(self, 'splash_preview_label'):
            return
        
        # Check VIDEO first (highest priority)
        bg_video = self.config.get('splash_video_path')
        if bg_video and os.path.exists(bg_video):
            try:
                import subprocess
                
                # Extract first frame using ffmpeg
                temp_preview = os.path.join(SCRIPT_DIR, "temp_preview_frame.jpg")
                
                cmd = [
                    'ffmpeg', '-i', bg_video,
                    '-vframes', '1', '-q:v', '2',
                    '-y', temp_preview
                ]
                
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=5,
                    creationflags=CREATE_NO_WINDOW if platform.system() == "Windows" else 0
                )
                
                if os.path.exists(temp_preview) and os.path.getsize(temp_preview) > 0:
                    pixmap = QPixmap(temp_preview)
                    
                    if not pixmap.isNull():
                        # Apply crop if needed
                        crop_data = self.config.get('splash_crop_data')
                        if crop_data:
                            pixmap = pixmap.copy(
                                crop_data['x'],
                                crop_data['y'],
                                crop_data['width'],
                                crop_data['height']
                            )
                        
                        scaled = pixmap.scaled(
                            250, 150,
                            Qt.KeepAspectRatio,
                            Qt.SmoothTransformation
                        )
                        self.splash_preview_label.setPixmap(scaled)
                        
                        # Add video indicator
                        self.splash_preview_label.setToolTip(f"Video: {os.path.basename(bg_video)}")
                        
                        # Clean up
                        try:
                            os.remove(temp_preview)
                        except:
                            pass
                        
                        logger.info(f"✅ Preview updated with video frame")
                        return
            
            except Exception as e:
                logger.error(f"Failed to extract video preview: {e}")
        
        # Check IMAGE/GIF second
        bg_image = self.config.get('splash_bg_image')
        crop_data = self.config.get('splash_crop_data')
        
        if bg_image and os.path.exists(bg_image):
            try:
                is_gif = bg_image.lower().endswith('.gif')
                
                if is_gif:
                    # Load first frame of GIF
                    movie = QMovie(bg_image)
                    movie.jumpToFrame(0)
                    pixmap = movie.currentPixmap()
                else:
                    # Load static image
                    pixmap = QPixmap(bg_image)
                
                if not pixmap.isNull():
                    # Apply crop if needed
                    if crop_data:
                        pixmap = pixmap.copy(
                            crop_data['x'],
                            crop_data['y'],
                            crop_data['width'],
                            crop_data['height']
                        )
                    
                    scaled = pixmap.scaled(
                        250, 150,
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation
                    )
                    self.splash_preview_label.setPixmap(scaled)
                    
                    # Add tooltip
                    media_type = "GIF" if is_gif else "Image"
                    self.splash_preview_label.setToolTip(f"{media_type}: {os.path.basename(bg_image)}")
                    
                    logger.info(f"✅ Preview updated with {media_type.lower()}")
                    return
            
            except Exception as e:
                logger.error(f"Failed to load splash preview: {e}")
        
        # No media set - show placeholder
        self.splash_preview_label.clear()
        self.splash_preview_label.setText("No Media Set\n\nClick 'Choose & Crop'\nto add image/GIF/video")
        self.splash_preview_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #3f3f55;
                border-radius: 8px;
                background-color: #1e1e2e;
                color: #64748b;
                font-size: 11px;
                font-weight: bold;
            }
        """)
        self.splash_preview_label.setAlignment(Qt.AlignCenter)
        self.splash_preview_label.setToolTip("No splash media configured")
        logger.info("Preview: No media set")
    
    def choose_splash_color(self):
        """Choose splash screen background color"""
        current_color = QColor(self.config.get('splash_bg_color', '#1e1e2e'))
        color = QColorDialog.getColor(current_color, self, "Choose Splash Background Color")
        
        if color.isValid():
            hex_color = color.name()
            self.config['splash_bg_color'] = hex_color
            self.splash_color_preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {hex_color};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
            self.console_log(f"Splash color changed to {hex_color}")
    
    def choose_splash_title_color(self):
        """Choose splash title text color"""
        current_color = QColor(self.config.get('splash_title_color', '#ffffff'))
        color = QColorDialog.getColor(current_color, self, "Choose Splash Title Color")
        
        if color.isValid():
            hex_color = color.name()
            self.config['splash_title_color'] = hex_color
            self.splash_title_color_preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {hex_color};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
            self.console_log(f"Splash title color changed to {hex_color}")
    
    def choose_splash_text_color(self):
        """Choose splash text color"""
        current_color = QColor(self.config.get('splash_text_color', '#cbd5e1'))
        color = QColorDialog.getColor(current_color, self, "Choose Splash Text Color")
        
        if color.isValid():
            hex_color = color.name()
            self.config['splash_text_color'] = hex_color
            self.splash_text_color_preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {hex_color};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
            self.console_log(f"Splash text color changed to {hex_color}")
    
    def on_splash_overlay_changed(self, state):
        """Handle splash overlay toggle"""
        if self.config.get('splash_bg_image') and os.path.exists(self.config['splash_bg_image']):
            if state == Qt.Checked:
                QMessageBox.information(
                    self,
                    "Overlay Enabled",
                    "Dark overlay will be shown over the splash image/GIF.\n"
                    "This may reduce image visibility but improves text readability."
                )
                self.console_log("Splash overlay enabled", "info")
            else:
                self.console_log("Splash overlay disabled for better image visibility", "info")
    
    def preview_splash_screen(self):
        """Preview splash screen with current settings"""
        try:
            # Gather all current settings from UI
            temp_config = {
                'splash_width': self.splash_width_spin.value(),
                'splash_height': self.splash_height_spin.value(),
                'splash_font': self.splash_font_combo.currentFont().family(),
                'splash_font_size': self.splash_font_size_spin.value(),
                'splash_bg_color': self.config.get('splash_bg_color', '#1e1e2e'),
                'splash_overlay_enabled': self.splash_overlay_check.isChecked(),
                'splash_title_color': self.config.get('splash_title_color', '#ffffff'),
                'splash_text_color': self.config.get('splash_text_color', '#cbd5e1'),
                'splash_bg_image': self.config.get('splash_bg_image'),
                'splash_video_path': self.config.get('splash_video_path'),
                'splash_crop_data': self.config.get('splash_crop_data'),
                'splash_gradient_type': self.config.get('splash_gradient_type', 'linear'),
                'splash_duration': self.splash_duration_spin.value(),  # âœ… Use current UI value
            }
            
            # Validate video file exists
            if temp_config.get('splash_video_path'):
                if not os.path.exists(temp_config['splash_video_path']):
                    QMessageBox.warning(
                        self, "Video Not Found",
                        f"Video file not found:\n{temp_config['splash_video_path']}\n\n"
                        "Please select a valid video file."
                    )
                    return
            
            # Validate image file exists
            if temp_config.get('splash_bg_image'):
                if not os.path.exists(temp_config['splash_bg_image']):
                    QMessageBox.warning(
                        self, "Image Not Found",
                        f"Image file not found:\n{temp_config['splash_bg_image']}\n\n"
                        "Please select a valid image file."
                    )
                    return
            
            # Create preview splash
            self.preview_splash_instance = CustomSplashScreen(temp_config)
            
            # Center on screen
            screen = QApplication.primaryScreen().geometry()
            self.preview_splash_instance.move(
                (screen.width() - self.preview_splash_instance.width()) // 2,
                (screen.height() - self.preview_splash_instance.height()) // 2
            )
            
            # Show splash
            self.preview_splash_instance.show()
            self.preview_splash_instance.raise_()
            self.preview_splash_instance.activateWindow()
            
            # Log preview
            duration_sec = temp_config['splash_duration']
            media_type = "Video" if temp_config.get('splash_video_path') else \
                        "GIF" if temp_config.get('splash_bg_image', '').lower().endswith('.gif') else \
                        "Image" if temp_config.get('splash_bg_image') else "Gradient"
            
            self.console_log(
                f"ðŸ'ï¸ Previewing splash screen ({media_type}, {duration_sec}s, "
                f"{temp_config['splash_width']}x{temp_config['splash_height']})",
                "info"
            )
            
            # Auto-close after configured duration
            duration_ms = int(duration_sec * 1000)
            QTimer.singleShot(duration_ms, lambda: self._close_preview_splash())
            
        except Exception as e:
            error_msg = f"Failed to preview splash: {str(e)}\n\n{traceback.format_exc()}"
            logger.error(error_msg)
            self.console_log(f"Preview error: {e}", "error")
            QMessageBox.critical(
                self, "Preview Error", 
                f"Failed to show preview:\n\n{e}\n\nCheck console for details."
            )
    
    def _close_preview_splash(self):
        """Safely close preview splash screen"""
        if hasattr(self, 'preview_splash_instance') and self.preview_splash_instance:
            try:
                self.preview_splash_instance.close()
                self.preview_splash_instance.deleteLater()
                self.preview_splash_instance = None
                self.console_log("Preview closed", "info")
            except Exception as e:
                logger.error(f"Error closing preview splash: {e}")
    # ==================== INSTANT FONT UPDATE METHODS ====================
    
    def on_font_changed(self, font: QFont):
        """Handle font change with instant update"""
        self.config["font"] = font.family()
        self.apply_font_settings()
        self.console_log(f"Font changed to {font.family()}", "success")
    
    def on_font_size_changed(self, size: int):
        """Handle font size change with instant update"""
        self.config["font_size"] = size
        self.apply_font_settings()
        self.console_log(f"Font size changed to {size}", "success")
    
    def apply_font_settings(self):
        """Apply font settings instantly across entire application"""
        font_family = self.config.get("font", "Segoe UI")
        font_size = self.config.get("font_size", 10)
        
        app_font = QFont(font_family, font_size)
        QApplication.instance().setFont(app_font)
        
        for widget in QApplication.instance().allWidgets():
            if widget and not isinstance(widget, QTextEdit):
                widget.setFont(app_font)
                widget.update()
        
        if hasattr(self, 'videos_table'):
            self.videos_table.update()
        if hasattr(self, 'downloads_table'):
            self.downloads_table.update()
        if hasattr(self, 'preview_list'):
            self.preview_list.update()
        
        self.console_log(f"Applied font: {font_family} {font_size}pt globally", "info")
    
    # ==================== THEME & APPEARANCE ====================
    
    def get_groupbox_style(self) -> str:
        """Get styled groupbox CSS"""
        accent = self.config.get('custom_accent_color', '#6366f1')
        return f"""
            QGroupBox {{
                background-color: #2a2a3e;
                border: 2px solid #3f3f55;
                border-radius: 12px;
                margin-top: 10px;
                padding: 15px;
                font-weight: bold;
                color: #f8fafc;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 5px;
                color: {accent};
            }}
        """
    
    def get_spinbox_style(self) -> str:
        """Get styled spinbox CSS"""
        return """
            QSpinBox {
                background-color: rgba(255, 255, 255, 0.05);
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 8px;
                color: #f8fafc;
            }
        """
    
    def apply_custom_theme(self):
        """Apply custom theme with user colors and gradients"""
        accent = self.config.get('custom_accent_color', '#6366f1')
        grad1 = self.config.get('gradient_color1', '#1e1e2e')
        grad2 = self.config.get('gradient_color2', '#2a2a3e')
        grad_type = self.config.get('gradient_type', 'linear')
        
        # Update preview labels if they exist
        if hasattr(self, 'grad_color1_preview'):
            self.grad_color1_preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {grad1};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
        
        if hasattr(self, 'grad_color2_preview'):
            self.grad_color2_preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {grad2};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
        
        if grad_type == 'linear':
            gradient = f"""
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 {grad1},
                    stop:1 {grad2}
                );
            """
        else:
            gradient = f"""
                background: qradialgradient(
                    cx:0.5, cy:0.5, radius:1,
                    stop:0 {grad1},
                    stop:1 {grad2}
                );
            """
        
        stylesheet = f"""
            QMainWindow, QWidget {{
                {gradient}
                color: #f8fafc;
            }}
            QLabel {{
                color: #f8fafc;
            }}
        """
        
        self.setStyleSheet(stylesheet)
        self.update_component_colors(accent)
        self.console_log(f"Applied custom theme: {grad_type} gradient ({grad1} to {grad2}), accent {accent}")


    def update_component_colors(self, accent_color: str):
        """Update all UI components with new accent color"""
        for widget in self.findChildren(ModernButton):
            widget.set_accent_color(accent_color)
        
        for widget in self.findChildren(ModernLineEdit):
            widget.set_accent_color(accent_color)
        
        for widget in self.findChildren(ModernComboBox):
            widget.set_accent_color(accent_color)
        
        for widget in self.findChildren(ModernTableWidget):
            widget.set_accent_color(accent_color)
        
        for widget in self.findChildren(ModernProgressBar):
            widget.set_accent_color(accent_color)
    
    def apply_theme(self, theme: str):
        """Apply predefined theme"""
        self.config["theme"] = theme
        
        if theme == "dark":
            self.config["gradient_color1"] = "#1e1e2e"
            self.config["gradient_color2"] = "#2a2a3e"
        else:
            self.config["gradient_color1"] = "#ffffff"
            self.config["gradient_color2"] = "#f1f5f9"
        
        self.apply_custom_theme()
        ConfigManager.save(self.config)
        self.console_log(f"Applied {theme} theme")
    
    def toggle_theme(self):
        """Toggle between dark and light theme"""
        current = self.config.get("theme", "dark")
        new_theme = "light" if current == "dark" else "dark"
        self.apply_theme(new_theme)
    
    def choose_accent_color(self):
        """Choose custom accent color"""
        current_color = QColor(self.config.get('custom_accent_color', '#6366f1'))
        color = QColorDialog.getColor(current_color, self, "Choose Accent Color")
        
        if color.isValid():
            hex_color = color.name()
            self.config['custom_accent_color'] = hex_color
            self.accent_color_preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {hex_color};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
            self.apply_custom_theme()
            self.console_log(f"Accent color changed to {hex_color}")
    
    def choose_gradient_color(self, color_num: int):
        """Choose gradient color"""
        config_key = f'gradient_color{color_num}'
        current_color = QColor(self.config.get(config_key, '#1e1e2e'))
        color = QColorDialog.getColor(current_color, self, f"Choose Gradient Color {color_num}")
        
        if color.isValid():
            hex_color = color.name()
            self.config[config_key] = hex_color
            
            preview = self.grad_color1_preview if color_num == 1 else self.grad_color2_preview
            preview.setStyleSheet(f"""
                QLabel {{
                    background-color: {hex_color};
                    border: 2px solid #3f3f55;
                    border-radius: 6px;
                }}
            """)
            self.apply_custom_theme()
            self.console_log(f"Gradient color {color_num} changed to {hex_color}")
    
    def update_bandwidth_label(self, value: int):
        """Update bandwidth limit label"""
        self.bandwidth_label.setText(f"{value} MB/s")
    
    # ==================== SETTINGS MANAGEMENT ====================
    
    def save_settings(self):
        """Save all settings including splash customization"""
        try:
            self.config["output_folder"] = self.folder_input.text()
            self.config["quality"] = self.quality_selector.currentText()
            self.config["audio_quality"] = self.audio_selector.currentText()
            self.config["font"] = self.font_selector.currentFont().family()
            self.config["font_size"] = self.font_size_spin.value()
            self.config["proxy"] = self.proxy_input.text()
            self.config["bandwidth_limit"] = self.bandwidth_slider.value() * 1024
            self.config["auto_retry"] = self.auto_retry_check.isChecked()
            self.config["max_retries"] = self.max_retries_spin.value()
            self.config["gradient_type"] = self.gradient_type_combo.currentText().lower()
            
            # CRITICAL FIX: Ensure gradient colors are explicitly saved
            if not self.config.get("gradient_color1"):
                self.config["gradient_color1"] = "#1e1e2e"
            if not self.config.get("gradient_color2"):
                self.config["gradient_color2"] = "#2a2a3e"
            
            # Save splash settings
            self.config["splash_width"] = self.splash_width_spin.value()
            self.config["splash_height"] = self.splash_height_spin.value()
            self.config["splash_font"] = self.splash_font_combo.currentFont().family()
            self.config["splash_font_size"] = self.splash_font_size_spin.value()
            self.config["splash_overlay_enabled"] = self.splash_overlay_check.isChecked()
            self.config["splash_duration"] = self.splash_duration_spin.value()
            lang_map = {"English": "en", "Spanish": "es", "French": "fr"}
            self.config["language"] = lang_map.get(self.language_selector.currentText(), "en")
            
            ConfigManager.save(self.config)
            
            # CRITICAL FIX: Apply theme immediately after saving
            self.apply_custom_theme()
            
            self.console_log("✓ Settings saved successfully", "success")
            QMessageBox.information(self, "Success", "Settings saved successfully!\nSplash screen changes will apply on next startup.")
        except Exception as e:
            self.console_log(f"✗ Failed to save settings: {e}", "error")
            QMessageBox.critical(self, "Error", f"Failed to save settings:\n{e}")


    def reset_settings(self):
        """Reset to default settings"""
        reply = QMessageBox.question(
            self, "Reset Settings",
            "Reset all settings to defaults?\nThis will clear splash customization too.",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.config = ConfigManager.DEFAULT_CONFIG.copy()
            ConfigManager.save(self.config)
            
            self.folder_input.setText(self.config["output_folder"])
            self.quality_selector.setCurrentText(self.config["quality"])
            self.audio_selector.setCurrentText(self.config["audio_quality"])
            self.font_selector.setCurrentFont(QFont(self.config["font"]))
            self.font_size_spin.setValue(self.config["font_size"])
            self.proxy_input.setText(self.config["proxy"])
            self.bandwidth_slider.setValue(self.config["bandwidth_limit"] // 1024)
            self.auto_retry_check.setChecked(self.config["auto_retry"])
            self.max_retries_spin.setValue(self.config["max_retries"])
            
            # Reset splash settings
            self.splash_width_spin.setValue(self.config["splash_width"])
            self.splash_height_spin.setValue(self.config["splash_height"])
            self.splash_font_combo.setCurrentFont(QFont(self.config["splash_font"]))
            self.splash_font_size_spin.setValue(self.config["splash_font_size"])
            self.splash_overlay_check.setChecked(self.config["splash_overlay_enabled"])
            
            self.apply_custom_theme()
            self.apply_font_settings()
            self.update_splash_preview()
            self.console_log("Settings reset to defaults", "success")
    
    # ==================== CORE FUNCTIONALITY ====================
    
    def fetch_url(self):
        """Fetch video information from URL with enhanced error handling"""
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Warning", "Please enter a YouTube URL")
            return
        
        if not re.match(r"https?://(www\.)?(youtube\.com|youtu\.be)/", url):
            QMessageBox.warning(self, "Warning", "Invalid YouTube URL")
            return
        
        is_playlist = "playlist" in url or ("list=" in url and "watch?v=" in url)
        
        # ✅ FIX: Enhanced logging
        media_type = 'playlist' if is_playlist else 'video'
        self.console_log(f"🔍 Fetching {media_type}: {url}", "info")
        self.statusBar().showMessage(f"Fetching {media_type} information...")
        
        self.playlist_count += 1
        
        # ✅ NEW: Show progress indicator
        self.url_input.setEnabled(False)
        
        try:
            fetcher = InfoExtractor(
                url, 
                is_playlist, 
                self.playlist_count, 
                self.config.get("cookies_path"), 
                self.config.get("proxy")
            )
            
            # ✅ FIX: Connect ALL signals before starting
            fetcher.finished.connect(self.on_info_fetched)
            fetcher.error.connect(self.on_info_error)
            fetcher.progress.connect(self.on_info_fetch_progress)
            
            # ✅ NEW: Add thread cleanup when finished
            fetcher.finished.connect(lambda: self.cleanup_fetcher(fetcher))
            fetcher.error.connect(lambda: self.cleanup_fetcher(fetcher))
            
            self.info_fetchers.append(fetcher)
            
            self.console_log(f"⏳ Starting background extraction...", "info")
            fetcher.start()
            
            # ✅ NEW: Add timeout watcher
            QTimer.singleShot(60000, lambda: self.check_fetcher_timeout(fetcher))
            
        except Exception as e:
            self.console_log(f"❌ Failed to start fetcher: {e}", "error")
            self.url_input.setEnabled(True)
            QMessageBox.critical(self, "Error", f"Failed to start extraction:\n{e}")

    def cleanup_fetcher(self, fetcher):
        """Clean up finished fetcher thread"""
        try:
            if fetcher in self.info_fetchers:
                self.info_fetchers.remove(fetcher)
            self.url_input.setEnabled(True)
            logger.info("🧹 Fetcher cleanup complete")
        except Exception as e:
            logger.error(f"Cleanup error: {e}")


    def check_fetcher_timeout(self, fetcher):
        """Check if fetcher is taking too long"""
        if fetcher in self.info_fetchers and fetcher.isRunning():
            logger.warning("⏱️ Fetcher timeout reached")
            self.console_log("⚠️ Extraction taking longer than expected...", "warning")
            
            reply = QMessageBox.question(
                self, "Long Extraction",
                "Video extraction is taking longer than expected.\n\n"
                "This can happen with large playlists or slow connections.\n\n"
                "Continue waiting?",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                fetcher.stop()
                self.cleanup_fetcher(fetcher)
                self.console_log("❌ Extraction cancelled by user", "error")


    def on_info_fetch_progress(self, current: int, total: int):
        """Update progress during VIDEO INFO fetching (InfoExtractor - 2 args)"""
        try:
            if total > 0:
                progress_percent = int((current / total) * 100)
                self.statusBar().showMessage(f"Fetching videos: {current}/{total} ({progress_percent}%)")
            else:
                self.statusBar().showMessage("Fetching videos...")
        except Exception as e:
            logger.error(f"Info progress error: {e}")
            self.statusBar().showMessage("Fetching...")
    
    def on_info_fetched(self, videos: List[Dict], playlist_index: int, playlist_title: str):
        """Handle fetched video information with LAZY thumbnail loading"""
        # ✅ FIX: Enhanced logging
        logger.info(f"🎬 on_info_fetched called with {len(videos)} videos")
        self.console_log(f"📥 Received {len(videos)} videos from background thread", "info")
        
        if not videos:
            self.console_log("⚠️ No videos found", "warning")
            QMessageBox.warning(self, "Warning", "No videos found in the URL")
            self.url_input.setEnabled(True)
            return

        # Add videos to list
        logger.info(f"📋 Adding videos to list (current count: {len(self.videos)})")
        self.videos.extend(videos)
        total_vids = len(self.videos)
        logger.info(f"✅ Total videos now: {total_vids}")

        # Reset to first page
        self.current_page = 0
        
        # ✅ CRITICAL: Force immediate table update
        logger.info("🔄 Forcing UI update...")
        QApplication.processEvents()
        
        # Update table
        self.console_log(f"📊 Updating videos table...", "info")
        self.update_videos_table()
        
        # Force repaint
        if hasattr(self, 'videos_table'):
            self.videos_table.viewport().update()
            QApplication.processEvents()
        
        self.console_log(f"✅ Table updated with {len(videos)} new videos", "success")

        # ✅ FIX: Download ONLY first 3 thumbnails
        first_index = max(0, total_vids - len(videos))
        thumbnails_to_load = min(3, len(videos))
        for i in range(thumbnails_to_load):
            video = self.videos[first_index + i]
            if video.get('thumbnail') and video.get('id'):
                self.thumbnail_downloader.add_to_queue(video['id'], video['thumbnail'])
        
        self.current_view_index = first_index
        self.update_thumbnail()

        msg = f"✅ Loaded {len(videos)} videos from {playlist_title} (Total: {total_vids})"
        self.console_log(msg, "success")
        self.statusBar().showMessage(msg)

        # ✅ Format analysis for small playlists
        if len(videos) <= 10:
            self.console_log("🔍 Analyzing available formats...", "info")
            fetcher = self.info_fetchers[-1] if self.info_fetchers else None
            if fetcher:
                common_formats = fetcher.extract_common_formats(videos)
                self.update_quality_selectors(common_formats)
                self.console_log(
                    f"✅ Found {len(common_formats['video'])} video qualities, "
                    f"{len(common_formats['audio'])} audio qualities",
                    "success"
                )
        else:
            self.console_log(
                f"⚡ Large playlist detected ({len(videos)} videos) - skipping format analysis for speed",
                "info"
            )

        # Desktop notification
        if notification:
            try:
                notification.notify(
                    title="Videos Loaded",
                    message=f"{len(videos)} videos loaded",
                    app_name=APP_NAME,
                    timeout=3
                )
            except:
                pass
    def on_info_error(self, error: str):
        """Handle info fetching errors with better user feedback"""
        self.console_log(f"❌ ERROR: {error}", "error")
        self.statusBar().showMessage("Error fetching video info")
        self.url_input.setEnabled(True)  # ✅ NEW: Re-enable input
        
        # ✅ FIX: Show specific error messages
        QMessageBox.critical(
            self, 
            "Extraction Failed", 
            f"Failed to fetch video information:\n\n{error}\n\n"
            "Possible solutions:\n"
            "• Check your internet connection\n"
            "• Try a different video/playlist\n"
            "• Import cookies if video requires sign-in\n"
            "• Wait a few minutes if rate-limited"
        )
    
    def on_thumbnail_ready(self, video_id: str, thumb_path: str):
        """Handle downloaded thumbnail with cache invalidation and fade-in effect"""
        # Update video data
        for video in self.videos:
            if video['id'] == video_id:
                video['thumbnail'] = thumb_path
                break

        # Invalidate cache so next check uses new file
        self.thumbnail_cache.invalidate(video_id)

        # Update display if currently viewing this video
        if (
            self.videos
            and 0 <= self.current_view_index < len(self.videos)
            and self.videos[self.current_view_index]['id'] == video_id
        ):
            # Load the new thumbnail pixmap
            pixmap = QPixmap(thumb_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    320, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                self.thumb_viewer.setPixmap(scaled)

                # ✨ Fade-in animation effect
                opacity_effect = QGraphicsOpacityEffect()
                self.thumb_viewer.setGraphicsEffect(opacity_effect)
                animation = QPropertyAnimation(opacity_effect, b"opacity")
                animation.setDuration(400)  # 400ms smooth fade-in
                animation.setStartValue(0.0)
                animation.setEndValue(1.0)
                animation.setEasingCurve(QEasingCurve.InOutQuad)

                # Store animation reference to prevent garbage collection
                if not hasattr(self, '_thumb_animations'):
                    self._thumb_animations = []
                self._thumb_animations.append(animation)
                animation.finished.connect(lambda: self._thumb_animations.remove(animation))

                animation.start()
            else:
                self.thumb_viewer.setText("No Thumbnail")
    # ==================== UI UPDATE METHODS ====================
    
    def update_videos_table(self):
        """Update videos table with PAGINATION to prevent freeze"""
        search_text = self.search_input.text().lower() if hasattr(self, 'search_input') else ""

        # ✅ FIX: Add debug logging
        self.console_log(f"📊 Updating table with {len(self.videos)} total videos", "info")

        # Disable updates during bulk changes
        self.videos_table.setUpdatesEnabled(False)
        self.videos_table.setSortingEnabled(False)
        self.videos_table.setRowCount(0)

        # Filter videos first (for search)
        filtered_videos = []
        for i, video in enumerate(self.videos):
            if search_text and search_text not in video['title'].lower():
                continue
            filtered_videos.append((i, video))

        # ✅ FIX: Log filtered count
        self.console_log(f"📋 Displaying {len(filtered_videos)} videos after filtering", "info")

        # Calculate pagination
        total_filtered = len(filtered_videos)
        self.total_pages = max(1, (total_filtered + self.videos_per_page - 1) // self.videos_per_page)

        # Ensure current page is valid
        if self.current_page >= self.total_pages:
            self.current_page = max(0, self.total_pages - 1)

        # Get videos for current page only
        start_idx = self.current_page * self.videos_per_page
        end_idx = min(start_idx + self.videos_per_page, total_filtered)
        page_videos = filtered_videos[start_idx:end_idx]

        # ✅ FIX: Display current page
        for idx, (original_idx, video) in enumerate(page_videos):
            row = self.videos_table.rowCount()
            self.videos_table.insertRow(row)

            self.videos_table.setItem(row, 0, QTableWidgetItem(str(original_idx + 1)))
            self.videos_table.setItem(row, 1, QTableWidgetItem(video['title']))
            self.videos_table.setItem(row, 2, QTableWidgetItem(video['playlist_title']))
            self.videos_table.setItem(row, 3, QTableWidgetItem(self.format_duration(video['duration'])))

            size_str = f"{video['size'] / (1024*1024):.2f} MB" if video.get('size') else "N/A"
            self.videos_table.setItem(row, 4, QTableWidgetItem(size_str))
            self.videos_table.setItem(row, 5, QTableWidgetItem("Ready"))
            self.videos_table.setItem(row, 6, QTableWidgetItem(video.get('notes', '')))

        # ✅ FIX: Force re-enable before updating pagination
        self.videos_table.setSortingEnabled(True)
        self.videos_table.setUpdatesEnabled(True)
        
        # ✅ FIX: Force immediate repaint
        self.videos_table.viewport().update()

        # Update pagination controls
        self.update_pagination_controls(total_filtered)

        # Update range selectors
        max_range = len(self.videos) if self.videos else 1
        if hasattr(self, 'range_start'):
            self.range_start.setMaximum(max_range)
        if hasattr(self, 'range_end'):
            self.range_end.setMaximum(max_range)
            self.range_end.setValue(max_range)
        
        # ✅ FIX: Log completion
        self.console_log(f"✅ Table updated with {len(page_videos)} rows", "info")
    def update_pagination_controls(self, total_videos: int):
        """Update pagination display"""
        if not hasattr(self, 'pagination_label'):
            return

        if total_videos == 0:
            self.pagination_label.setText("No videos to display")
            self.first_page_btn.setEnabled(False)
            self.prev_page_btn.setEnabled(False)
            self.next_page_btn.setEnabled(False)
            self.last_page_btn.setEnabled(False)
            return

        start = self.current_page * self.videos_per_page + 1
        end = min((self.current_page + 1) * self.videos_per_page, total_videos)

        self.pagination_label.setText(
            f"Showing {start}-{end} of {total_videos} videos | Page {self.current_page + 1}/{max(1, self.total_pages)}"
        )

        # Enable/disable navigation buttons
        self.prev_page_btn.setEnabled(self.current_page > 0)
        self.next_page_btn.setEnabled(self.current_page < self.total_pages - 1)
        self.first_page_btn.setEnabled(self.current_page > 0)
        self.last_page_btn.setEnabled(self.current_page < self.total_pages - 1)


    def go_to_prev_page(self):
        """Navigate to previous page"""
        if self.current_page > 0:
            self.current_page -= 1
            self.update_videos_table()
            self.console_log(f"📄 Page {self.current_page + 1}/{self.total_pages}", "info")


    def go_to_next_page(self):
        """Navigate to next page"""
        if self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.update_videos_table()
            self.console_log(f"📄 Page {self.current_page + 1}/{self.total_pages}", "info")


    def go_to_first_page(self):
        """Navigate to first page"""
        if self.current_page != 0:
            self.current_page = 0
            self.update_videos_table()
            self.console_log(f"📄 First page", "info")


    def go_to_last_page(self):
        """Navigate to last page"""
        if self.current_page != self.total_pages - 1:
            self.current_page = max(0, self.total_pages - 1)
            self.update_videos_table()
            self.console_log(f"📄 Last page", "info")


    def jump_to_page(self):
        """Jump to specific page"""
        if self.total_pages <= 1:
            QMessageBox.information(self, "Info", "Only one page available")
            return

        page_num, ok = QInputDialog.getInt(
            self, "Jump to Page",
            f"Enter page number (1-{self.total_pages}):",
            self.current_page + 1, 1, self.total_pages, 1
        )

        if ok:
            self.current_page = page_num - 1
            self.update_videos_table()
            self.console_log(f"📄 Jumped to page {page_num}", "info")


    def change_videos_per_page(self, value: str):
        """Change videos per page"""
        try:
            new_per_page = int(value)
            if new_per_page != self.videos_per_page:
                self.videos_per_page = new_per_page
                self.current_page = 0  # Reset to first page
                self.update_videos_table()
                self.console_log(f"📊 Showing {new_per_page} videos per page", "info")
        except ValueError:
            pass            

    def update_preview_list(self):
        """Update preview list with virtual scrolling for performance"""
        self.preview_list.setRowCount(0)

        # OPTIMIZED: Limit initial display to prevent freeze
        MAX_PREVIEW_ITEMS = 100
        display_count = min(len(self.videos), MAX_PREVIEW_ITEMS)

        for i in range(display_count):
            video = self.videos[i]
            row = self.preview_list.rowCount()
            self.preview_list.insertRow(row)
            self.preview_list.setItem(row, 0, QTableWidgetItem(str(i + 1)))
            self.preview_list.setItem(row, 1, QTableWidgetItem(video['title']))

        if len(self.videos) > MAX_PREVIEW_ITEMS:
            # Add indicator row
            row = self.preview_list.rowCount()
            self.preview_list.insertRow(row)
            self.preview_list.setItem(row, 0, QTableWidgetItem("..."))
            self.preview_list.setItem(
                row, 1, QTableWidgetItem(f"+ {len(self.videos) - MAX_PREVIEW_ITEMS} more videos")
            )
    def update_thumbnail(self):
        """Update thumbnail display with smart prefetching (only nearby videos)"""
        default_thumb = os.path.join(SCRIPT_DIR, "default_thumbnail.png")

        if not os.path.exists(default_thumb):
            self.create_default_thumbnail(default_thumb)

        if self.videos and 0 <= self.current_view_index < len(self.videos):
            video = self.videos[self.current_view_index]
            thumb_path = os.path.join(THUMB_CACHE_DIR, f"{video['id']}.jpg")

            # ✅ Check if thumbnail exists locally
            if os.path.exists(thumb_path):
                # Already downloaded - show it immediately
                pixmap = QPixmap(thumb_path)
                if not pixmap.isNull():
                    scaled = pixmap.scaled(320, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    self.thumb_viewer.setPixmap(scaled)
                else:
                    self.thumb_viewer.setText("Loading...")
            else:
                # Not downloaded yet - show placeholder
                pixmap = QPixmap(default_thumb)
                scaled = pixmap.scaled(320, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.thumb_viewer.setPixmap(scaled)

                # 🔥 Download ONLY this thumbnail now
                thumb = video.get("thumbnail")
                vid_id = video.get("id")
                if thumb and vid_id:
                    self.thumbnail_downloader.add_to_queue(vid_id, thumb)

            # ✅ FIX: Smart prefetch - preload ONLY next 2 thumbnails (not all future ones)
            for offset in range(1, 3):  # Next 2 videos only
                next_index = self.current_view_index + offset
                if next_index < len(self.videos):
                    next_video = self.videos[next_index]
                    next_thumb_path = os.path.join(THUMB_CACHE_DIR, f"{next_video['id']}.jpg")

                    # Silently download next thumbnail if not exists
                    next_thumb = next_video.get("thumbnail")
                    next_vid_id = next_video.get("id")
                    if not os.path.exists(next_thumb_path) and next_thumb and next_vid_id:
                        self.thumbnail_downloader.add_to_queue(next_vid_id, next_thumb)

            self.video_counter.setText(f"{self.current_view_index + 1} / {len(self.videos)}")
        else:
            self.thumb_viewer.setText("No Video")
            self.video_counter.setText("0 / 0")

    def create_default_thumbnail(self, path: str):
        """Create default thumbnail image"""
        try:
            img = QImage(320, 180, QImage.Format_RGB32)
            img.fill(QColor(30, 30, 46))
            
            painter = QPainter(img)
            painter.setPen(QPen(QColor(248, 250, 252)))
            painter.setFont(QFont("Arial", 16, QFont.Bold))
            painter.drawText(img.rect(), Qt.AlignCenter, "No Thumbnail")
            painter.end()
            
            os.makedirs(os.path.dirname(path), exist_ok=True)
            img.save(path)
        except Exception as e:
            logger.error(f"Failed to create default thumbnail: {e}")
    

    # ==================== NAVIGATION METHODS ====================
    def prev_video(self):
        """Navigate to previous video"""
        if self.current_view_index > 0:
            self.current_view_index -= 1
            self.update_thumbnail()


    def next_video(self):
        """Navigate to next video"""
        if self.current_view_index < len(self.videos) - 1:
            self.current_view_index += 1
            self.update_thumbnail()


    # ==================== DOWNLOAD METHODS ====================
    
    # ==================== MODIFIED DOWNLOAD METHODS ====================

    def download_selected(self):
        """Download selected videos with INSTANT start"""
        selected_rows = sorted(set(index.row() for index in self.videos_table.selectedIndexes()))
        if not selected_rows:
            QMessageBox.warning(self, "Warning", "No videos selected")
            return
        
        # Validate custom quality values
        video_quality = self.get_custom_video_quality()
        
        if video_quality is None:
            QMessageBox.warning(self, "Invalid Quality", "Please enter a valid video quality (144-2160)")
            return
        
        # Audio quality handling
        if self.audio_only.isChecked():
            audio_quality = self.get_custom_audio_quality()
            if audio_quality is None:
                QMessageBox.warning(self, "Invalid Quality", "Please enter a valid audio quality (32-320)")
                return
        else:
            audio_quality = "best"
        
        added = 0
        duplicates = 0
        for row in selected_rows:
            if row < len(self.videos):
                video = self.videos[row]
                # Check by video ID to prevent duplicates
                if not any(v['id'] == video['id'] for v, _ in self.download_queue):
                    self.download_queue.append((video, row))
                    added += 1
                else:
                    duplicates += 1
        
        if added > 0:
            self.update_downloads_table()
            
            # ✅ FIX: Force immediate start
            QTimer.singleShot(50, self.start_next_download)
            
            quality_info = f"Quality: {video_quality} / {audio_quality}"
            if self.custom_video_quality_check.isChecked():
                quality_info = "🎯 " + quality_info + " (Custom)"
            self.console_log(f"✅ Added {added} videos to queue | {quality_info}")
            if duplicates > 0:
                self.console_log(f"⚠️ Skipped {duplicates} duplicate(s)", "warning")
        else:
            self.console_log("⚠️ All selected videos already in queue", "warning")


    def download_range(self):
        """Download videos in specified range"""
        start = self.range_start.value() - 1
        end = self.range_end.value()
        
        if start < 0 or end > len(self.videos) or start >= end:
            QMessageBox.warning(self, "Warning", "Invalid range specified")
            return
        
        # Validate custom quality values
        video_quality = self.get_custom_video_quality()
        
        if video_quality is None:
            QMessageBox.warning(self, "Invalid Quality", "Please check your custom quality values")
            return
        
        self.download_by_range(start, end)
    
    def download_by_range(self, start: int, end: int):
        """Download videos in range with INSTANT start"""
        if not self.videos:
            QMessageBox.warning(self, "Warning", "No videos available to download")
            return
        
        # Validate custom quality values
        video_quality = self.get_custom_video_quality()
        
        if video_quality is None:
            QMessageBox.warning(self, "Invalid Quality", "Please check your custom quality values")
            return
        
        # Audio handling based on mode
        if self.audio_only.isChecked():
            audio_quality = self.get_custom_audio_quality()
            if audio_quality is None:
                QMessageBox.warning(self, "Invalid Quality", "Please check your custom audio quality")
                return
        else:
            audio_quality = "best"
        
        added = 0
        for i in range(start, min(end, len(self.videos))):
            video = self.videos[i]
            if not any(v['url'] == video['url'] for v, _ in self.download_queue):
                self.download_queue.append((video, i))
                added += 1
        
        if added > 0:
            self.update_downloads_table()
            
            # ✅ FIX: Force immediate start
            QTimer.singleShot(50, self.start_next_download)
            
            quality_info = f"Quality: {video_quality} / {audio_quality}"
            if self.custom_video_quality_check.isChecked():
                quality_info = "🎯 " + quality_info + " (Custom)"
            self.console_log(f"Added {added} videos to download queue | {quality_info}")

    def start_next_download(self):
        """Start next download in queue - INSTANT START"""
        # Check if queue is empty
        if not self.download_queue:
            self.console_log("📭 Download queue is empty", "info")
            return
        
        # Check concurrent download limit
        active_downloads = sum(1 for t in self.download_threads if t.isRunning())
        if active_downloads >= 3:
            self.console_log(f"⏸️ Max concurrent downloads (3) reached, waiting...", "info")
            return
        
        # Get next video from queue
        video, index = self.download_queue[0]
        
        # Get quality values
        video_quality = self.get_custom_video_quality()
        
        # Audio quality determination
        if self.audio_only.isChecked():
            audio_quality = self.get_custom_audio_quality()
            if audio_quality is None:
                audio_quality = "128"
        else:
            audio_quality = "best"
        
        # Fallback for video quality
        if video_quality is None:
            video_quality = "mp4:720"
            self.console_log("⚠️ Using default video quality: 720p", "warning")
        
        # ✅ FIX: Update table row status IMMEDIATELY
        for row in range(self.downloads_table.rowCount()):
            if self.downloads_table.item(row, 1).text() == video['title']:
                self.downloads_table.item(row, 5).setText("🔄 Starting...")
                self.downloads_table.item(row, 6).setText("▶️")
                break
        
        # Create downloader thread
        downloader = VideoDownloader(
            video,
            self.folder_input.text(),
            video_quality,
            audio_quality,
            index,
            self.audio_only.isChecked(),
            self.video_only.isChecked(),
            self.config.get("cookies_path"),
            self.config.get("proxy"),
            self.max_retries_spin.value(),
            self.bandwidth_slider.value() * 1024
        )
        
        # Connect signals
        downloader.progress.connect(self.on_download_progress)
        downloader.finished.connect(self.on_download_finished)
        downloader.error.connect(self.on_download_error)
        
        # Add to threads list
        self.download_threads.append(downloader)
        
        # ✅ FIX: START THE THREAD!
        downloader.start()
        
        # Enhanced logging
        quality_suffix = ""
        if self.custom_video_quality_check.isChecked():
            if video_quality.count(':') == 2:
                fmt, height, fps = video_quality.split(':')
                quality_suffix = f" [🎯 Custom: {height}p@{fps}fps / {audio_quality}]"
            else:
                quality_suffix = f" [🎯 Custom: {video_quality} / {audio_quality}]"
        elif self.audio_only.isChecked():
            quality_suffix = f" [🎵 Audio-only: {audio_quality}kbps]"
        else:
            quality_suffix = f" [{video_quality} / best audio]"
        
        self.console_log(f"🚀 Started downloading: {video['title']}{quality_suffix}", "success")
        self.statusBar().showMessage(f"Downloading: {video['title']}")
        
        # ✅ FIX: Force UI update
        QApplication.processEvents()


    def update_downloads_table(self):
        """Update downloads table display"""
        self.downloads_table.setRowCount(0)
        
        for i, (video, index) in enumerate(self.download_queue):
            row = self.downloads_table.rowCount()
            self.downloads_table.insertRow(row)
            
            self.downloads_table.setItem(row, 0, QTableWidgetItem(str(index + 1)))
            self.downloads_table.setItem(row, 1, QTableWidgetItem(video['title']))
            
            progress = ModernProgressBar()
            self.downloads_table.setCellWidget(row, 2, progress)
            
            self.downloads_table.setItem(row, 3, QTableWidgetItem("Waiting..."))
            self.downloads_table.setItem(row, 4, QTableWidgetItem("--:--"))
            self.downloads_table.setItem(row, 5, QTableWidgetItem("Queued"))
            self.downloads_table.setItem(row, 6, QTableWidgetItem("⏳"))
    
    def on_download_progress(self, title: str, percent: int, speed: str, eta: str):
        """Handle download progress updates"""
        for row in range(self.downloads_table.rowCount()):
            if self.downloads_table.item(row, 1).text() == title:
                progress_bar = self.downloads_table.cellWidget(row, 2)
                if progress_bar:
                    progress_bar.setValue(percent)
                
                self.downloads_table.item(row, 3).setText(speed)
                self.downloads_table.item(row, 4).setText(eta)
                self.downloads_table.item(row, 5).setText("📥 Downloading")
                
                # Animated spinner
                animations = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
                self.downloads_table.item(row, 6).setText(animations[percent % 10])
                break


    def on_download_finished(self, title: str, index: int):
        """Handle download completion"""
        # Remove from queue
        self.download_queue = [(v, i) for v, i in self.download_queue if v['title'] != title]
        
        # Update downloads table
        self.update_downloads_table()
        
        # Update videos table status
        for row in range(self.videos_table.rowCount()):
            if self.videos_table.item(row, 0).text() == str(index + 1):
                self.videos_table.item(row, 5).setText("✅ Downloaded")
                break
        
        # Clean up finished threads
        self.download_threads = [t for t in self.download_threads if not t.isFinished()]
        
        self.console_log(f"✅ Completed: {title}", "success")
        self.statusBar().showMessage(f"Downloaded: {title}")
        
        # Desktop notification
        if notification:
            try:
                notification.notify(
                    title="Download Complete",
                    message=title,
                    app_name=APP_NAME,
                    timeout=3
                )
            except:
                pass
        
        # ✅ FIX: Start next download with delay to prevent race condition
        QTimer.singleShot(100, self.start_next_download)

    def on_download_error(self, title: str, error: str):
        """Handle download errors"""
        # Remove from queue
        self.download_queue = [(v, i) for v, i in self.download_queue if v['title'] != title]
        
        # Update table
        self.update_downloads_table()
        
        self.console_log(f"❌ FAILED: {title} - {error}", "error")
        
        # Auto-retry if enabled
        if self.auto_retry_check.isChecked():
            for video in self.videos:
                if video['title'] == title:
                    for thread in self.download_threads:
                        if hasattr(thread, 'video_info') and thread.video_info['title'] == title:
                            if thread.retry_count <= thread.max_retries:
                                self.download_queue.append((video, thread.index))
                                self.update_downloads_table()
                                self.console_log(f"🔄 Retrying: {title}", "warning")
                            break
                    break
        
        # Clean up threads
        self.download_threads = [t for t in self.download_threads if not t.isFinished()]
        
        # Start next download
        QTimer.singleShot(100, self.start_next_download)

    def pause_all_downloads(self):
        """Pause all active downloads"""
        for thread in self.download_threads:
            if thread.isRunning():
                thread.pause()
        self.console_log("Paused all downloads")
        self.statusBar().showMessage("Downloads paused")
    
    def resume_all_downloads(self):
        """Resume all paused downloads"""
        for thread in self.download_threads:
            if thread.isRunning():
                thread.resume()
        self.console_log("Resumed all downloads")
        self.statusBar().showMessage("Downloads resumed")
    
    def set_priority_download(self):
        """Move selected download to front of queue"""
        selected_rows = sorted(set(index.row() for index in self.downloads_table.selectedIndexes()))
        if not selected_rows:
            QMessageBox.warning(self, "Warning", "Select a download to prioritize")
            return
        
        for row in reversed(selected_rows):
            if row < len(self.download_queue):
                item = self.download_queue.pop(row)
                self.download_queue.insert(0, item)
        
        self.update_downloads_table()
        self.console_log("Download prioritized")
    
    def move_download_up(self):
        """Move selected download up in queue"""
        selected_rows = sorted(set(index.row() for index in self.downloads_table.selectedIndexes()))
        if not selected_rows or selected_rows[0] == 0:
            return
        
        for row in selected_rows:
            if row > 0:
                self.download_queue[row], self.download_queue[row - 1] = \
                    self.download_queue[row - 1], self.download_queue[row]
        
        self.update_downloads_table()
    
    def move_download_down(self):
        """Move selected download down in queue"""
        selected_rows = sorted(set(index.row() for index in self.downloads_table.selectedIndexes()), reverse=True)
        if not selected_rows or selected_rows[0] == len(self.download_queue) - 1:
            return
        
        for row in selected_rows:
            if row < len(self.download_queue) - 1:
                self.download_queue[row], self.download_queue[row + 1] = \
                    self.download_queue[row + 1], self.download_queue[row]
        
        self.update_downloads_table()
    
    def clear_all_downloads(self):
        """Clear all downloads"""
        reply = QMessageBox.question(
            self, "Clear All",
            "Cancel and clear all downloads?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            for thread in self.download_threads:
                if thread.isRunning():
                    thread.stop()
            self.download_threads.clear()
            self.download_queue.clear()
            self.update_downloads_table()
            self.console_log("Cleared all downloads")
    
    # ==================== CONTEXT MENUS ====================
    
    def show_video_context_menu(self, position):
        """Show context menu for videos table"""
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background-color: #2a2a3e;
                color: #f8fafc;
                border: 2px solid #6366f1;
                border-radius: 8px;
            }
            QMenu::item:selected {
                background-color: #6366f1;
            }
        """)
        
        add_note = menu.addAction("📝 Add Note")
        check_formats = menu.addAction("🎬 Check Available Formats")
        
        open_url = menu.addAction("🌐 Open in Browser")
        copy_url = menu.addAction("📋 Copy URL")
        download_video = menu.addAction("⬇️ Download This Video")
        remove_video = menu.addAction("🗑️ Remove Video")
        
        action = menu.exec_(self.videos_table.viewport().mapToGlobal(position))
        row = self.videos_table.currentRow()
        
        if row < 0 or row >= len(self.videos):
            return
        
        if action == add_note:
            note, ok = QInputDialog.getText(self, "Add Note", "Note:", text=self.videos[row]['notes'])
            if ok:
                self.videos[row]['notes'] = note
                self.update_videos_table()
        elif action == check_formats:
            self.show_format_checker(self.videos[row])
        
        elif action == open_url:
            QDesktopServices.openUrl(QUrl(self.videos[row]['url']))
        elif action == copy_url:
            QApplication.clipboard().setText(self.videos[row]['url'])
            self.console_log("URL copied to clipboard")
        elif action == download_video:
            video = self.videos[row]
            if not any(v['url'] == video['url'] for v, _ in self.download_queue):
                self.download_queue.append((video, row))
                self.update_downloads_table()
                self.start_next_download()
                self.console_log(f"Added {video['title']} to download queue")
        elif action == remove_video:
            self.videos.pop(row)
            self.update_videos_table()
            
    
    def show_download_context_menu(self, position):
        """Show context menu for downloads table"""
        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background-color: #2a2a3e;
                color: #f8fafc;
                border: 2px solid #6366f1;
                border-radius: 8px;
            }
            QMenu::item:selected {
                background-color: #6366f1;
            }
        """)
        
        pause_download = menu.addAction("⏸️ Pause")
        resume_download = menu.addAction("▶️ Resume")
        menu.addSeparator()
        priority_download = menu.addAction("⚡ Set Priority")
        move_up = menu.addAction("⬆️ Move Up")
        move_down = menu.addAction("⬇️ Move Down")
        menu.addSeparator()
        cancel_download = menu.addAction("✖ Cancel Download")
        open_folder = menu.addAction("📁 Open Output Folder")
        
        action = menu.exec_(self.downloads_table.viewport().mapToGlobal(position))
        row = self.downloads_table.currentRow()
        
        if row < 0:
            return
        
        if action == pause_download:
            if row < len(self.download_threads):
                self.download_threads[row].pause()
                self.console_log("Download paused")
        elif action == resume_download:
            if row < len(self.download_threads):
                self.download_threads[row].resume()
                self.console_log("Download resumed")
        elif action == priority_download:
            if row < len(self.download_queue):
                item = self.download_queue.pop(row)
                self.download_queue.insert(0, item)
                self.update_downloads_table()
                self.console_log("Download prioritized")
        elif action == move_up:
            if row > 0 and row < len(self.download_queue):
                self.download_queue[row], self.download_queue[row - 1] = \
                    self.download_queue[row - 1], self.download_queue[row]
                self.update_downloads_table()
        elif action == move_down:
            if row < len(self.download_queue) - 1:
                self.download_queue[row], self.download_queue[row + 1] = \
                    self.download_queue[row + 1], self.download_queue[row]
                self.update_downloads_table()
        elif action == cancel_download:
            if row < len(self.download_threads):
                self.download_threads[row].stop()
            if row < len(self.download_queue):
                self.download_queue.pop(row)
            self.update_downloads_table()
            self.console_log("Download cancelled")
        elif action == open_folder:
            self.show_download_folder()
    
    def show_format_checker(self, video: Dict):
        """Show available formats dialog for a video"""
        dialog = FormatCheckerDialog(video, self.config, self)
        dialog.show()
    
    # ==================== IMPORT/EXPORT ====================
    
    def export_video_list(self):
        """Export video list to CSV"""
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Video List", "", "CSV Files (*.csv)")
        if not file_name:
            return
        
        if not file_name.endswith('.csv'):
            file_name += '.csv'
        
        try:
            with open(file_name, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["Index", "Title", "URL", "Playlist", "Duration", "Size", "Notes"])
                
                for i, video in enumerate(self.videos):
                    writer.writerow([
                        i + 1,
                        video['title'],
                        video['url'],
                        video['playlist_title'],
                        self.format_duration(video['duration']),
                        f"{video['size'] / (1024*1024):.2f} MB" if video['size'] else "N/A",
                        video['notes']
                    ])
            
            self.console_log(f"Exported video list to {file_name}", "success")
            QMessageBox.information(self, "Success", "Video list exported successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Export failed:\n{e}")
            self.console_log(f"Export error: {e}", "error")
    
    def import_video_list(self):
        """Import video list from CSV"""
        file_name, _ = QFileDialog.getOpenFileName(self, "Import Video List", "", "CSV Files (*.csv)")
        if not file_name:
            return
        
        try:
            with open(file_name, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)
                
                imported = 0
                for row in reader:
                    if len(row) >= 3:
                        url = row[2]
                        if re.match(r"https?://(www\.)?(youtube\.com|youtu\.be)/", url):
                            video_id = ''
                            if 'watch?v=' in url:
                                video_id = url.split('watch?v=')[1].split('&')[0]
                            elif 'youtu.be/' in url:
                                video_id = url.split('youtu.be/')[1].split('?')[0]
                            
                            video = {
                                'id': video_id,
                                'title': row[1] if len(row) > 1 else 'Unknown',
                                'thumbnail': f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg",
                                'url': url,
                                'size': 0,
                                'duration': 0,
                                'views': 0,
                                'likes': 0,
                                'upload_date': '',
                                'channel': '',
                                'description': '',
                                'tags': [],
                                'category': '',
                                'comment_count': 0,
                                'playlist_index': self.playlist_count,
                                'playlist_title': row[3] if len(row) > 3 else 'Imported',
                                'notes': row[6] if len(row) > 6 else ''
                            }
                            
                            self.videos.append(video)
                            self.thumbnail_downloader.add_to_queue(video_id, video['thumbnail'])
                            imported += 1
            
            self.update_videos_table()
            #view_list()
            self.console_log(f"Imported {imported} videos", "success")
            QMessageBox.information(self, "Success", f"Imported {imported} videos!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Import failed:\n{e}")
            self.console_log(f"Import error: {e}", "error")
    
    def export_settings(self):
        """Export all settings and state"""
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Settings", "", "JSON Files (*.json)")
        if not file_name:
            return
        
        if not file_name.endswith('.json'):
            file_name += '.json'
        
        try:
            state = {
                "config": self.config,
                "videos": self.videos,
                "download_queue": self.download_queue,
                "playlist_count": self.playlist_count
            }
            
            with open(file_name, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=4)
            
            self.console_log(f"Exported settings to {file_name}", "success")
            QMessageBox.information(self, "Success", "Settings exported successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Export failed:\n{e}")
            self.console_log(f"Export error: {e}", "error")
    
    def import_settings(self):
        """Import settings and state"""
        file_name, _ = QFileDialog.getOpenFileName(self, "Import Settings", "", "JSON Files (*.json)")
        if not file_name:
            return
        
        try:
            with open(file_name, 'r', encoding='utf-8') as f:
                state = json.load(f)
            
            self.config = state.get("config", self.config)
            self.videos = state.get("videos", [])
            self.download_queue = state.get("download_queue", [])
            self.playlist_count = state.get("playlist_count", 0)
            
            self.folder_input.setText(self.config["output_folder"])
            self.quality_selector.setCurrentText(self.config["quality"])
            self.audio_selector.setCurrentText(self.config["audio_quality"])
            
            self.update_videos_table()
            
            self.update_downloads_table()
            self.update_thumbnail()
            
            ConfigManager.save(self.config)
            self.apply_custom_theme()
            self.apply_font_settings()
            self.console_log(f"Imported settings from {file_name}", "success")
            QMessageBox.information(self, "Success", "Settings imported successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Import failed:\n{e}")
            self.console_log(f"Import error: {e}", "error")
    
    def import_cookies(self):
        """Import cookies file"""
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Import Cookies",
            "", "Cookies Files (*.txt *.json *.sqlite)"
        )
        if not file_name:
            return
        
        try:
            if file_name.endswith('.json'):
                with open(file_name, 'r', encoding='utf-8') as f:
                    cookies = json.load(f)
                
                if isinstance(cookies, dict) and "cookies" in cookies:
                    cookies = cookies["cookies"]
                
                netscape_path = file_name.replace('.json', '_netscape.txt')
                with open(netscape_path, 'w', encoding='utf-8') as f:
                    f.write("# Netscape HTTP Cookie File\n")
                    for cookie in cookies:
                        domain = cookie.get("domain", "")
                        flag = "TRUE" if not cookie.get("hostOnly", False) else "FALSE"
                        path = cookie.get("path", "/")
                        secure = "TRUE" if cookie.get("secure", False) else "FALSE"
                        expires = str(int(cookie.get("expirationDate", 0)))
                        name = cookie.get("name", "")
                        value = cookie.get("value", "")
                        f.write(f"{domain}\t{flag}\t{path}\t{secure}\t{expires}\t{name}\t{value}\n")
                
                file_name = netscape_path
            
            self.config["cookies_path"] = file_name
            ConfigManager.save(self.config)
            self.console_log(f"Imported cookies from {file_name}", "success")
            QMessageBox.information(self, "Success", "Cookies imported successfully!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Cookie import failed:\n{e}")
            self.console_log(f"Cookie import error: {e}", "error")
    
    def batch_import_urls(self):
        """Import URLs from file with progress dialog"""
        file_name, _ = QFileDialog.getOpenFileName(self, "Import URLs", "", "Text Files (*.txt);;CSV Files (*.csv)")
        if not file_name:
            return
        
        try:
            with open(file_name, 'r', encoding='utf-8') as f:
                if file_name.endswith('.csv'):
                    reader = csv.reader(f)
                    urls = [row[0] for row in reader if row and re.match(r"https?://", row[0])]
                else:
                    urls = [line.strip() for line in f if re.match(r"https?://", line.strip())]
            
            # Filter YouTube URLs
            youtube_urls = [url for url in urls if re.match(r"https?://(www\.)?(youtube\.com|youtu\.be)/", url)]
            
            if not youtube_urls:
                QMessageBox.warning(self, "Warning", "No valid YouTube URLs found in file")
                return
            
            # Warn about large imports
            if len(youtube_urls) > 20:
                reply = QMessageBox.question(
                    self, "Large Import",
                    f"You're importing {len(youtube_urls)} URLs.\n"
                    f"This may take several minutes and could freeze the UI.\n\n"
                    f"Continue?",
                    QMessageBox.Yes | QMessageBox.No
                )
                if reply != QMessageBox.Yes:
                    return
            
            # Create progress dialog
            progress = QProgressDialog("Importing URLs...", "Cancel", 0, len(youtube_urls), self)
            progress.setWindowModality(Qt.WindowModal)
            progress.setWindowTitle("Batch Import")
            progress.setStyleSheet("""
                QProgressDialog {
                    background-color: #2a2a3e;
                    color: #f8fafc;
                }
            """)
            
            imported = 0
            failed = 0
            
            for i, url in enumerate(youtube_urls):
                if progress.wasCanceled():
                    break
                
                progress.setValue(i)
                progress.setLabelText(f"Importing {i+1}/{len(youtube_urls)}...\n{url[:60]}...")
                QApplication.processEvents()
                
                try:
                    self.url_input.setText(url)
                    self.fetch_url()
                    imported += 1
                    
                    # CRITICAL: Small delay to prevent overwhelming yt-dlp
                    import time
                    time.sleep(0.5)
                except Exception as e:
                    logger.error(f"Failed to import {url}: {e}")
                    failed += 1
                
                QApplication.processEvents()
            
            progress.setValue(len(youtube_urls))
            
            result_msg = f"✅ Imported: {imported}\n❌ Failed: {failed}"
            self.console_log(result_msg, "success" if failed == 0 else "warning")
            QMessageBox.information(self, "Import Complete", result_msg)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to import URLs: {e}")
            self.console_log(f"Batch import error: {e}", "error")


    # ==================== LOGS & CONSOLE ====================
    
    def show_logs(self):
        """Show log file in dialog"""
        try:
            with open(LOG_FILE, 'r', encoding='utf-8') as f:
                logs = f.read()
            
            dialog = QDialog(self)
            dialog.setWindowTitle("Log Viewer")
            dialog.setMinimumSize(700, 500)
            
            layout = QVBoxLayout(dialog)
            
            text_edit = QTextEdit()
            text_edit.setReadOnly(True)
            text_edit.setPlainText(logs)
            text_edit.setStyleSheet(self.console_output.styleSheet())
            layout.addWidget(text_edit)
            
            close_btn = ModernButton("Close")
            close_btn.clicked.connect(dialog.accept)
            layout.addWidget(close_btn)
            
            dialog.exec_()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to open logs:\n{e}")
    
    def clear_logs(self):
        """Clear log file"""
        try:
            open(LOG_FILE, 'w').close()
            self.console_log("Logs cleared", "success")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to clear logs:\n{e}")
    
    def clear_console(self):
        """Clear console output"""
        self.console_output.clear()
        self.console_output.append("=== Console Cleared ===")
    
    def export_logs(self):
        """Export logs to file"""
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Logs", "", "Text Files (*.txt)")
        if not file_name:
            return
        
        try:
            with open(LOG_FILE, 'r', encoding='utf-8') as src:
                with open(file_name, 'w', encoding='utf-8') as dst:
                    dst.write(src.read())
            
            self.console_log(f"Logs exported to {file_name}", "success")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Export failed:\n{e}")
    
    def console_log(self, message: str, level: str = "info"):
        """Add message to console output"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        if level == "error":
            color = "#ff4444"
            prefix = "✗"
        elif level == "success":
            color = "#00ff00"
            prefix = "✓"
        elif level == "warning":
            color = "#ffaa00"
            prefix = "⚠"
        else:
            color = "#00ff00"
            prefix = "ℹ"
        
        formatted = f'<span style="color: #888;">[{timestamp}]</span> <span style="color: {color};">{prefix}</span> {message}'
        self.console_output.append(formatted)
        logger.info(f"{prefix} {message}")
    
    # ==================== SYSTEM INTEGRATION ====================
    
    def setup_clipboard_monitoring(self):
        """Monitor clipboard for YouTube URLs"""
        self.clipboard = QApplication.clipboard()
        self.clipboard.dataChanged.connect(self.check_clipboard)
    
    def check_clipboard(self):
        """Check clipboard for YouTube URLs"""
        text = self.clipboard.text().strip()
        
        # Check if it's a valid YouTube URL and different from last
        if text and text != self.last_clipboard:
            if re.match(r"https?://(www\.)?(youtube\.com|youtu\.be)/", text):
                self.last_clipboard = text  # Update immediately
                QTimer.singleShot(200, lambda: self.show_clipboard_dialog(text))


    def show_clipboard_dialog(self, url: str):
        """Show dialog for detected URL"""
        dialog = QDialog(self)
        dialog.setWindowTitle("YouTube URL Detected")
        dialog.setStyleSheet("QDialog { background-color: #2a2a3e; }")
        
        layout = QVBoxLayout(dialog)
        
        label = QLabel(f"Detected YouTube URL:\n\n{url}\n\nWhat would you like to do?")
        label.setWordWrap(True)
        label.setStyleSheet("color: #f8fafc; font-size: 13px;")
        layout.addWidget(label)
        
        btn_layout = QHBoxLayout()
        
        use_btn = ModernButton("Use This URL")
        use_btn.clicked.connect(lambda: self.handle_clipboard_url(url, "use", dialog))
        
        add_btn = ModernButton("Add to List")
        add_btn.clicked.connect(lambda: self.handle_clipboard_url(url, "add", dialog))
        
        cancel_btn = ModernButton("Cancel")
        cancel_btn.clicked.connect(dialog.reject)
        
        btn_layout.addWidget(use_btn)
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)
        
        dialog.exec_()
    
    def handle_clipboard_url(self, url: str, action: str, dialog: QDialog):
        """Handle clipboard URL action"""
        dialog.accept()  # Close dialog first
        
        if action == "use":
            self.videos.clear()
            self.current_view_index = 0
            self.console_log("Cleared previous videos, fetching new URL...")
        elif action == "add":
            self.console_log(f"Adding URL to existing list...")
        
        self.url_input.setText(url)
        QTimer.singleShot(100, self.fetch_url)  # Delay to ensure dialog closes


    def setup_system_tray(self):
        """Setup system tray icon"""
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(self.style().SP_ComputerIcon))
        
        tray_menu = QMenu()
        tray_menu.setStyleSheet("""
            QMenu {
                background-color: #2a2a3e;
                color: #f8fafc;
                border: 2px solid #6366f1;
                border-radius: 8px;
            }
            QMenu::item:selected {
                background-color: #6366f1;
            }
        """)
        
        show_action = tray_menu.addAction("Show")
        show_action.triggered.connect(self.show)
        
        hide_action = tray_menu.addAction("Hide")
        hide_action.triggered.connect(self.hide)
        
        tray_menu.addSeparator()
        
        quit_action = tray_menu.addAction("Quit")
        quit_action.triggered.connect(self.close)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()
    
    def on_tray_activated(self, reason):
        """Handle tray icon activation"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.show()
    
    def minimize_to_tray(self):
        """Minimize window to system tray"""
        self.hide()
        self.tray_icon.showMessage(
            APP_NAME,
            "Application minimized to tray",
            QSystemTrayIcon.Information,
            2000
        )
    
    def setup_shortcuts(self):
        """Setup keyboard shortcuts"""
        QShortcut(QKeySequence("Ctrl+Q"), self, self.close)
        QShortcut(QKeySequence("Ctrl+F"), self, self.url_input.setFocus)
        QShortcut(QKeySequence("Ctrl+D"), self, lambda: self.download_by_range(0, len(self.videos)))
        QShortcut(QKeySequence("Ctrl+T"), self, self.toggle_theme)
        QShortcut(QKeySequence("Ctrl+O"), self, self.browse_folder)
        QShortcut(QKeySequence("Ctrl+S"), self, self.save_settings)
    
    # ==================== UTILITY METHODS ====================
    
    def format_duration(self, seconds: float) -> str:
        """Format duration in seconds to HH:MM:SS"""
        if not seconds or seconds < 0:
            return "N/A"
        seconds = int(seconds)  # Convert float to int safely
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes:02d}:{secs:02d}"
    
    def browse_folder(self):
        """Browse for output folder"""
        folder = QFileDialog.getExistingDirectory(self, "Select Download Folder", self.folder_input.text())
        if folder:
            self.folder_input.setText(folder)
            self.config["output_folder"] = folder
            ConfigManager.save(self.config)
    
    def test_proxy(self):
        """Test proxy connection"""
        proxy = self.proxy_input.text().strip()
        if not proxy:
            QMessageBox.warning(self, "Warning", "No proxy configured")
            return
        
        self.console_log(f"Testing proxy: {proxy}")
        try:
            response = requests.get(
                "https://www.youtube.com",
                proxies={"http": proxy, "https": proxy},
                timeout=10
            )
            if response.status_code == 200:
                QMessageBox.information(self, "Success", "Proxy is working!")
                self.console_log("Proxy test successful", "success")
            else:
                QMessageBox.warning(self, "Failed", f"Proxy returned status {response.status_code}")
                self.console_log(f"Proxy test failed: {response.status_code}", "error")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Proxy test failed:\n{e}")
            self.console_log(f"Proxy test error: {e}", "error")
    
    def schedule_downloads(self):
        """Schedule downloads for later"""
        schedule_time = self.schedule_time.dateTime().toPyDateTime()
        if schedule_time <= datetime.now():
            QMessageBox.warning(self, "Warning", "Schedule time must be in the future")
            return
        
        delay_ms = int((schedule_time - datetime.now()).total_seconds() * 1000)
        QTimer.singleShot(delay_ms, self.start_scheduled_downloads)
        
        self.console_log(f"Downloads scheduled for {schedule_time.strftime('%Y-%m-%d %H:%M:%S')}", "success")
        QMessageBox.information(self, "Scheduled", f"Downloads will start at {schedule_time.strftime('%H:%M:%S')}")
    
    def start_scheduled_downloads(self):
        """Start scheduled downloads"""
        self.console_log("Starting scheduled downloads", "success")
        self.download_by_range(0, len(self.videos))
    
    # ==================== UPDATES & TOOLS ====================
    
    def update_ytdlp(self):
        """Update yt-dlp with thread-safe UI updates"""
        self.console_log("Starting yt-dlp update...")
        
        # Connect signals to slots (connect once, e.g., in __init__)
        # Assuming connections are in __init__: self.status_signal.connect(self._update_status) etc.
        
        # Create update tab
        update_tab = QWidget()
        layout = QVBoxLayout(update_tab)
        layout.setSpacing(20)
        layout.setContentsMargins(40, 40, 40, 40)
        
        # Header
        header = QLabel("⚡ Updating yt-dlp")
        header.setStyleSheet("""
            QLabel {
                font-size: 24px;
                font-weight: bold;
                color: #6366f1;
                padding: 20px;
            }
        """)
        header.setAlignment(Qt.AlignCenter)
        layout.addWidget(header)
        
        # Status label
        self.update_status_label = QLabel("🔄 Running update command...")
        self.update_status_label.setStyleSheet("""
            QLabel {
                font-size: 14px;
                color: #f8fafc;
                padding: 15px;
                background-color: #2a2a3e;
                border-radius: 8px;
                border: 2px solid #6366f1;
            }
        """)
        self.update_status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.update_status_label)
        
        # Progress bar
        self.update_progress_bar = QProgressBar()
        self.update_progress_bar.setRange(0, 0)  # Indeterminate
        self.update_progress_bar.setMinimumHeight(25)
        self.update_progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                border-radius: 10px;
                background-color: rgba(255, 255, 255, 0.1);
                text-align: center;
                color: #f8fafc;
            }
            QProgressBar::chunk {
                border-radius: 10px;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #6366f1,
                    stop:1 #818cf8
                );
            }
        """)
        layout.addWidget(self.update_progress_bar)
        
        # Output console
        output_label = QLabel("📋 Update Output:")
        output_label.setStyleSheet("color: #cbd5e1; font-weight: bold;")
        layout.addWidget(output_label)
        
        self.update_output_text = QTextEdit()
        self.update_output_text.setReadOnly(True)
        self.update_output_text.setStyleSheet("""
            QTextEdit {
                background-color: #0a0a0a;
                border: 2px solid #3f3f55;
                border-radius: 8px;
                padding: 10px;
                color: #00ff00;
                font-family: 'Courier New', monospace;
                font-size: 11px;
            }
        """)
        self.update_output_text.append("=== yt-dlp Update Started ===\n")
        self.update_output_text.append("Running: yt-dlp -U\n")
        layout.addWidget(self.update_output_text)
        
        layout.addStretch()
        
        # Add tab
        self.update_tab_index = self.tabs.addTab(update_tab, "⚡ Updating yt-dlp...")
        self.tabs.setCurrentIndex(self.update_tab_index)
        
        # Run update in background thread
        self.update_thread = threading.Thread(target=self._run_yt_dlp_update, daemon=True)
        self.update_thread.start()

    def _run_yt_dlp_update(self):
        """Run yt-dlp update in background thread"""
        try:
            self.status_signal.emit("⬇️ Downloading update...")
            self.progress_range_signal.emit((0, 0))  # Keep indeterminate
            
            # Simple subprocess call
            if platform.system() == "Windows":
                cmd = ["yt-dlp", "-U"]
                creationflags = CREATE_NO_WINDOW
            else:
                cmd = ["yt-dlp", "-U"]
                creationflags = 0
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                creationflags=creationflags
            )
            
            # Process output
            output = result.stdout + result.stderr
            self.output_signal.emit("\n" + output)
            
            # Check result
            if result.returncode == 0:
                if "already up to date" in output.lower() or "latest version" in output.lower():
                    self.status_signal.emit("✅ Already at latest version!")
                    self.output_signal.emit("\n✅ RESULT: You're already running the latest version!")
                    self.log_message_signal.emit(("✅ yt-dlp is already up to date", "success"))
                else:
                    self.status_signal.emit("✅ Update completed successfully!")
                    self.output_signal.emit("\n✅ RESULT: Update finished successfully!")
                    self.log_message_signal.emit(("✅ yt-dlp updated successfully", "success"))
                
                self.progress_range_signal.emit((0, 100))
                self.progress_value_signal.emit(100)
                self.tab_text_signal.emit("✅ Update Complete")
                
                # Auto-close after 3 seconds
                QTimer.singleShot(3000, lambda: self.close_tab_signal.emit(self.update_tab_index))
            else:
                self.status_signal.emit("❌ Update failed!")
                self.output_signal.emit("\n❌ RESULT: Update failed!")
                self.log_message_signal.emit(("❌ yt-dlp update failed", "error"))
                self.tab_text_signal.emit("❌ Update Failed")
            
        except subprocess.TimeoutExpired:
            self.status_signal.emit("⏱️ Update timeout!")
            self.output_signal.emit("\n⏱️ RESULT: Update took too long")
            self.log_message_signal.emit(("⏱️ Update timeout", "error"))
            self.tab_text_signal.emit("⏱️ Timeout")
        
        except Exception as e:
            self.status_signal.emit("❌ Update error!")
            self.output_signal.emit(f"\n❌ ERROR: {str(e)}")
            self.log_message_signal.emit((f"❌ Update error: {e}", "error"))
            self.tab_text_signal.emit("❌ Error")

    def _update_status(self, text):
        """Update status label text and style"""
        self.update_status_label.setText(text)
        
        # Update style based on text content
        if "✅" in text:
            color = "#10b981"
        elif "❌" in text or "⏱️" in text:
            color = "#ef4444" if "❌" in text else "#f59e0b"
        else:
            color = "#6366f1"
        
        self.update_status_label.setStyleSheet(self.update_status_label.styleSheet().replace(
            "border: 2px solid #6366f1;", f"border: 2px solid {color};"
        ))

    def _update_output(self, text):
        """Append to output text"""
        self.update_output_text.append(text)

    def _update_progress_range(self, range_tuple):
        """Update progress bar range"""
        self.update_progress_bar.setRange(*range_tuple)

    def _update_progress_value(self, value):
        """Update progress bar value"""
        self.update_progress_bar.setValue(value)

    def _update_tab_text(self, text):
        """Update tab title"""
        if 0 <= self.update_tab_index < self.tabs.count():
            self.tabs.setTabText(self.update_tab_index, text)

    def _close_update_tab(self, tab_index):
        """Close the update tab"""
        if 0 <= tab_index < self.tabs.count():
            self.tabs.removeTab(tab_index)
            self.console_log("Update tab closed", "info")

    def show_download_folder(self):
        """Open download folder in file explorer"""
        folder = self.folder_input.text()
        if os.path.exists(folder):
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        else:
            QMessageBox.warning(self, "Warning", "Download folder does not exist")
    
    def show_about(self):
        """Show about dialog"""
        about_text = f"""
        <h2>{APP_NAME}</h2>
        <p><b>Version:</b> {VERSION}</p>
        <p><b>Author:</b> {AUTHOR}</p>
        <br>
        <p>A powerful YouTube downloader with modern UI featuring:</p>
        <ul>
            <li>🎬 Animated GIF splash screen with cropper</li>
            <li>⚡ Instant font updates without restart</li>
            <li>🎨 Fully customizable splash screen (size, fonts, colors, overlay)</li>
            <li>📋 Playlist support with batch downloads</li>
            <li>👁️ Video preview with embedded player</li>
            <li>⏰ Download scheduling</li>
            <li>🌐 Bandwidth limiting & proxy support</li>
            <li>🍪 Cookie support for premium content</li>
            <li>🎨 Custom themes & gradients</li>
            <li>🔍 Format checker with detailed info</li>
            <li>📊 Real-time progress tracking</li>
            <li>💾 Session management</li>
            <li>And much more!</li>
        </ul>
        <br>
        <p>© 2025 {AUTHOR}</p>
        """
        
        QMessageBox.about(self, "About", about_text)
    
    # ==================== SESSION MANAGEMENT ====================
    
    def check_restore_session(self):
        """Check if previous session should be restored"""
        state = StateManager.load_state()
        if state:
            reply = QMessageBox.question(
                self, "Restore Session",
                "A previous session was found. Restore it?",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                self.restore_session(state)
                StateManager.clear_state()
            else:
                StateManager.clear_state()
    
    def restore_session(self, state: Dict):
        """Restore previous session"""
        self.console_log("Restoring previous session...")
        
        self.videos = state.get("videos", [])
        self.download_queue = state.get("download_queue", [])
        self.current_view_index = state.get("current_view_index", 0)
        self.playlist_count = state.get("playlist_count", 0)
        
        self.url_input.setText(state.get("url_input", ""))
        self.quality_selector.setCurrentText(state.get("quality", "mp4:720"))
        self.audio_selector.setCurrentText(state.get("audio_quality", "128"))
        self.audio_only.setChecked(state.get("audio_only", False))
        self.video_only.setChecked(state.get("video_only", False))
        self.folder_input.setText(state.get("output_folder", ""))
        
        self.config = state.get("config", self.config)
        
        self.update_videos_table()
        #view_list()
        self.update_downloads_table()
        self.update_thumbnail()
        
        self.console_log("Session restored successfully", "success")
    
    def on_tab_changed(self, index: int):
        """Handle tab changes - NO AUTO-LOAD for Preview tab"""
        tab_name = self.tabs.tabText(index)
        self.console_log(f"Switched to {tab_name} tab")

  # Just shows metadata + placeholder

    # ==================== PREVIEW ENGINE MANAGEMENT ====================
    # =================== Deleted for now ===================                                                                                                                   


    def clear_thumbnail_cache(self):
        """Clear thumbnail cache folder"""
        try:
            if not os.path.exists(THUMB_CACHE_DIR):
                QMessageBox.information(self, "Info", "Thumbnail cache is already empty")
                return

            # Calculate cache size
            total_size = 0
            file_count = 0
            for filename in os.listdir(THUMB_CACHE_DIR):
                filepath = os.path.join(THUMB_CACHE_DIR, filename)
                if os.path.isfile(filepath):
                    total_size += os.path.getsize(filepath)
                    file_count += 1

            if file_count == 0:
                QMessageBox.information(self, "Info", "Thumbnail cache is already empty")
                return

            size_mb = total_size / (1024 * 1024)

            # Confirm deletion
            reply = QMessageBox.question(
                self, "Clear Thumbnail Cache",
                f"Delete {file_count} thumbnails ({size_mb:.2f} MB)?\n\n"
                "This will free up disk space but thumbnails will need to be re-downloaded.",
                QMessageBox.Yes | QMessageBox.No
            )

            if reply == QMessageBox.Yes:
                # Delete all files
                deleted = 0
                for filename in os.listdir(THUMB_CACHE_DIR):
                    filepath = os.path.join(THUMB_CACHE_DIR, filename)
                    try:
                        if os.path.isfile(filepath):
                            os.remove(filepath)
                            deleted += 1
                    except Exception as e:
                        logger.error(f"Failed to delete {filepath}: {e}")

                # Clear downloaded set in thumbnail downloader
                if hasattr(self, 'thumbnail_downloader'):
                    self.thumbnail_downloader.downloaded.clear()
                
                self.thumbnail_cache.clear()  # ⬅️ ADD THIS
                 

                self.console_log(f"🗑️ Cleared {deleted} thumbnails ({size_mb:.2f} MB)", "success")
                QMessageBox.information(
                    self, "Success",
                    f"Cleared {deleted} thumbnails\nFreed {size_mb:.2f} MB of disk space"
                )

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to clear cache:\n{e}")
            self.console_log(f"Cache clear error: {e}", "error")        
    
    # ==================== CLEANUP ====================
    
    def closeEvent(self, event):
        """Handle application close"""
        active_downloads = sum(1 for t in self.download_threads if t.isRunning())
        
        if active_downloads > 0:
            reply = QMessageBox.question(
                self, "Active Downloads",
                f"{active_downloads} downloads in progress. Really quit?",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                event.ignore()
                return
        
        reply = QMessageBox.question(
            self, "Save Session",
            "Save current session for next time?",
            QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel
        )
        
        if reply == QMessageBox.Cancel:
            event.ignore()
            return
        
        if reply == QMessageBox.Yes:
            StateManager.save_state(self)
            self.console_log("Session saved")
        else:
            StateManager.clear_state()
        
        # Clean up resources
        self.thumbnail_downloader.stop()
        
        for fetcher in self.info_fetchers:
            fetcher.stop()
        
        for thread in self.download_threads:
            thread.stop()
        
        self.tray_icon.hide()
        event.accept()

# ==================== APPLICATION ENTRY POINT ====================
def main():
    """Application entry point with proper initialization order"""
    print(f"=== {APP_NAME} v{VERSION} Starting ===")
    logger.info(f"=== {APP_NAME} v{VERSION} Starting ===")

    try:
        # CRITICAL: Create QApplication FIRST before any QWidget
        app = QApplication(sys.argv)
        app.setApplicationName(APP_NAME)
        app.setApplicationVersion(VERSION)
        app.setStyle(QStyleFactory.create("Fusion"))

        # Set application palette
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(30, 30, 46))
        palette.setColor(QPalette.WindowText, QColor(248, 250, 252))
        palette.setColor(QPalette.Base, QColor(42, 42, 62))
        palette.setColor(QPalette.AlternateBase, QColor(30, 30, 46))
        palette.setColor(QPalette.Text, QColor(248, 250, 252))
        palette.setColor(QPalette.Button, QColor(42, 42, 62))
        palette.setColor(QPalette.ButtonText, QColor(248, 250, 252))
        app.setPalette(palette)

        print("Checking dependencies...")
        logger.info("Checking dependencies...")

        checker = DependencyChecker()
        missing_deps = checker.check_all()

        if missing_deps:
            print(f"Missing dependencies: {', '.join(missing_deps)}")
            logger.warning(f"Missing dependencies: {', '.join(missing_deps)}")

            dialog = DependencyDialog(missing_deps, checker)
            result = dialog.exec_()

            if result != QDialog.Accepted:
                print("User cancelled dependency installation. Exiting.")
                logger.info("User cancelled dependency installation")
                QMessageBox.warning(
                    None,
                    "Installation Cancelled",
                    "Dependencies were not installed. The application cannot start.",
                    QMessageBox.Ok,
                )
                return 1
    
            print("Verifying installation...")
            logger.info("Verifying installation...")
            remaining_missing = checker.check_all()
    
            if remaining_missing:
                print(f"Still missing: {', '.join(remaining_missing)}")
                logger.error(f"Still missing dependencies: {', '.join(remaining_missing)}")
    
                reply = QMessageBox.question(
                    None,
                    "Incomplete Installation",
                    f"Some dependencies are still missing:\n{', '.join(remaining_missing)}\n\n"
                    "The application may not work correctly.\n\n"
                    "Continue anyway?",
                    QMessageBox.Yes | QMessageBox.No,
                )

                if reply != QMessageBox.Yes:
                    print("User chose not to continue. Exiting.")
                    return 1
            else:
                print("✓ All dependencies verified!")
                logger.info("All dependencies verified successfully")
        else:
            print("✓ All dependencies satisfied")
            logger.info("All dependencies satisfied")
    
        print("Loading application...")
        logger.info("Loading main application window")
        
        # Load config for splash screen
        config = ConfigManager.load()
        
        # ✅ FIX: Create splash screen with proper lifecycle management
        splash = CustomSplashScreen(config)
        
        # Center splash on screen
        screen = app.primaryScreen().geometry()
        splash.move(
            (screen.width() - splash.width()) // 2,
            (screen.height() - splash.height()) // 2,
        )
        splash.show()
        app.processEvents()
        
        # Simulate loading phases with INSTANT transitions
        splash.update_message("Initializing components...")
        app.processEvents()
        
        splash.update_message("Loading configuration...")
        app.processEvents()
        
        splash.update_message("Preparing interface...")
        app.processEvents()
        
        # Create main window
        window = YouTubeDownloader()
        
        # Get configured duration
        splash_duration = int(config.get('splash_duration', 3) * 1000)

        # ✅ CRITICAL FIX: Proper splash close handling
        def close_splash_and_show():
            try:
                # Check if splash still exists before trying to close
                if splash and not splash.isHidden():
                    splash.hide()
                    # Let Qt handle deletion safely
                    splash.deleteLater()
            except RuntimeError:
                # Splash already deleted - ignore error
                pass
            except Exception as e:
                logger.error(f"Splash close error (non-critical): {e}")
            
            # Show main window
            try:
                window.show()
                window.showMaximized()
                window.console_log(f"Welcome to {APP_NAME} v{VERSION}! Created by {AUTHOR}", "success")
                window.console_log("✅ All features loaded: VLC video playback, dynamic quality detection", "success")
                window.check_restore_session()
            except Exception as e:
                logger.error(f"Window show error: {e}")

        # ✅ FIX: Use exact duration without extra delay
        QTimer.singleShot(splash_duration, close_splash_and_show)

        print("✓ Application started successfully!")
        logger.info("Application started successfully")
     
        return app.exec_()
   
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        logger.error(traceback.format_exc())
        print(f"Fatal error: {e}")
        traceback.print_exc()
    
        try:
            QMessageBox.critical(
                None,
                "Fatal Error",
                f"Application failed to start:\n\n{str(e)}\n\n"
                f"Check log file at:\n{LOG_FILE}",
                QMessageBox.Ok,
            )
        except Exception:
            pass

        return 1




if __name__ == "__main__":
    sys.exit(main())
