"""Cross-platform UI utilities and design system for Avex"""
import platform


# ===== DESIGN SYSTEM COLORS =====
class Colors:
    # Base
    BG_PRIMARY = "#0F172A"       # Main background (deep navy)
    BG_SECONDARY = "#1E293B"     # Card/sidebar background
    BG_TERTIARY = "#334155"      # Elevated surfaces
    BG_HOVER = "#475569"         # Hover state

    # Accent
    ACCENT = "#3B82F6"           # Primary blue
    ACCENT_HOVER = "#2563EB"     # Darker blue hover
    ACCENT_LIGHT = "#60A5FA"     # Light blue for text highlights
    ACCENT_SUBTLE = "#1E3A5F"    # Subtle blue background
    ACCENT_DIM = "#172554"       # Very subtle blue

    # Status
    SUCCESS = "#10B981"
    SUCCESS_HOVER = "#059669"
    SUCCESS_SUBTLE = "#064E3B"
    ERROR = "#EF4444"
    ERROR_HOVER = "#DC2626"
    ERROR_SUBTLE = "#450A0A"
    WARNING = "#F59E0B"
    WARNING_HOVER = "#D97706"
    INFO = "#3B82F6"

    # Text
    TEXT_PRIMARY = "#F1F5F9"     # Main text (near white)
    TEXT_SECONDARY = "#94A3B8"   # Muted text
    TEXT_MUTED = "#64748B"       # Very muted
    TEXT_DISABLED = "#475569"    # Disabled state

    # Borders
    BORDER = "#334155"
    BORDER_LIGHT = "#475569"

    # Sidebar
    SIDEBAR_BG = "#0B1120"
    SIDEBAR_ACTIVE = "#1E3A5F"
    SIDEBAR_HOVER = "#172033"

    # Input
    INPUT_BG = "#1E293B"
    INPUT_BORDER = "#334155"
    INPUT_FOCUS = "#3B82F6"

    # Chat bubbles
    CHAT_USER_BG = "#2563EB"
    CHAT_ASSISTANT_BG = "#1E293B"

    # Notification
    NOTIF_SUCCESS = "#065F46"
    NOTIF_ERROR = "#991B1B"
    NOTIF_INFO = "#1E40AF"
    NOTIF_WARNING = "#92400E"


# ===== FONT DETECTION =====
_cached_font_family = None

def _detect_font():
    """Detect the best available font for the current platform."""
    global _cached_font_family
    if _cached_font_family:
        return _cached_font_family

    system = platform.system()

    if system == "Windows":
        _cached_font_family = "Segoe UI"
        return _cached_font_family
    elif system == "Darwin":
        _cached_font_family = "SF Pro Display"
        return _cached_font_family

    # Linux — check for available fonts in preference order
    preferred = [
        "Inter", "Ubuntu", "Noto Sans", "Cantarell",
        "DejaVu Sans", "Liberation Sans", "Helvetica", "Arial", "Sans",
    ]
    try:
        import tkinter
        import tkinter.font
        root = tkinter._default_root
        if root:
            available = set(tkinter.font.families(root))
            for font in preferred:
                if font in available:
                    _cached_font_family = font
                    return _cached_font_family
    except Exception:
        pass

    _cached_font_family = "Sans"
    return _cached_font_family


def get_system_font(size=13, weight="normal"):
    """Get the appropriate system font based on OS with Linux fallback detection"""
    font_family = _detect_font()

    if weight == "normal":
        return (font_family, size)
    else:
        return (font_family, size, weight)
