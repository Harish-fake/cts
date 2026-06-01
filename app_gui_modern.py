import customtkinter as ctk
from tkinter import filedialog

# ===== IMPORT AVEX LOGIC =====
from ai_engine import ask_ai
from reminders import add_reminder, set_app_instance as set_reminder_app
from projects import get_last_project
from location import find_coffee_shops
from memory import init_memory, save_memory, recall_last_memory
from github_secure_uploader import upload_project_with_token, validate_token
from github_accounts import (
    init_accounts,
    add_account,
    get_accounts,
    get_token_by_id,
    delete_account_by_id
)
from github_repo_browser import get_repositories
from github_file_uploader import upload_file_to_repo
from github_repo_creator import create_folder, create_file
from ui_utils import get_system_font, Colors
from help_guide import show_setup_help
from ui_scroll_page import ScrollPage
from ui_select_list import SelectListPage, InputFormPage, NotificationBanner
from ui_page_animator import PageAnimator
from ui_repo_card import RepoCard
from ui_splash import Splash
from ollama_manager import ensure_ollama_ready, is_ollama_installed, set_cancel_event, uninstall_ollama, kill_active_process
import threading
import time
import re

# ===== INITIALIZE =====
init_memory()
init_accounts()

# ===== INTENT DETECTION =====
def detect_intent(text):
    text = text.lower()
    if "help setup" in text:
        return "HELP_SETUP"
    elif "add github account" in text:
        return "ADD_GITHUB_ACCOUNT"
    elif "delete github account" in text:
        return "DELETE_GITHUB_ACCOUNT"
    elif "upload project on github" in text:
        return "UPLOAD_GITHUB"
    elif "show repos" in text:
        return "SHOW_REPOS"
    elif "upload file on repo" in text:
        return "UPLOAD_FILE_REPO"
    elif "create folder" in text or "create file" in text:
        return "CREATE_REPO_ITEM"
    elif text.startswith("remember"):
        return "SAVE_MEMORY"
    elif text.startswith("what is my") or text.startswith("do you remember"):
        return "RECALL_MEMORY"
    elif "remind me" in text:
        return "REMINDER"
    elif "last project" in text:
        return "PROJECT"
    elif "coffee" in text or "near" in text:
        return "LOCATION"
    else:
        return "CHAT"

# ===== THEME =====
ctk.set_appearance_mode("dark")       # "light" also available
ctk.set_default_color_theme("blue")   # modern material look


class AvexApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Avex — Private Developer Assistant")
        self.geometry("1060x700")
        self.minsize(960, 640)
        self.configure(fg_color=Colors.BG_PRIMARY)
        
        # Set app icon
        try:
            self.iconbitmap("assets/icon.ico")
        except:
            pass

        # ===== STATE =====
        self.selected_account = None
        self.selected_repo = None
        self.workflow_context = {}
        self.active_nav = None  # Track active sidebar button

        # ===== LAYOUT =====
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.create_header()
        self.create_sidebar()
        self.create_statusbar()
        self.create_notification_area()

        # ===== PAGE CONTAINER =====
        self.page_container = ctk.CTkFrame(self, fg_color=Colors.BG_PRIMARY)
        self.page_container.grid(row=1, column=1, sticky="nsew")
        self.page_container.grid_rowconfigure(0, weight=1)
        self.page_container.grid_columnconfigure(0, weight=1)

        self.animator = PageAnimator(self.page_container)
        self.page = ScrollPage(self.page_container)

        # Connect reminders to GUI notifications
        set_reminder_app(self)

        self.show_home()

    # ================= NOTIFICATION =================
    def create_notification_area(self):
        self.notification_frame = ctk.CTkFrame(
            self, height=0, fg_color="transparent"
        )
        self.notification_frame.grid(row=0, column=1, sticky="ew", padx=8, pady=(2, 0))

    def show_notification(self, message, msg_type="info"):
        for widget in self.notification_frame.winfo_children():
            widget.destroy()
        NotificationBanner(self.notification_frame, message, msg_type).pack()

    # ================= HEADER =================
    def create_header(self):
        self.header = ctk.CTkFrame(
            self, height=56, corner_radius=0,
            fg_color=Colors.BG_SECONDARY,
            border_width=0
        )
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.header.grid_columnconfigure(1, weight=1)

        # Logo
        ctk.CTkLabel(
            self.header,
            text="◆  AVEX",
            font=get_system_font(18, "bold"),
            text_color=Colors.ACCENT
        ).grid(row=0, column=0, padx=28, pady=14)

        # Separator dot
        ctk.CTkLabel(
            self.header, text="•",
            font=get_system_font(14),
            text_color=Colors.TEXT_DISABLED
        ).grid(row=0, column=1, sticky="w", padx=(0, 6))

        # Page title
        self.header_title = ctk.CTkLabel(
            self.header,
            text="Home",
            font=get_system_font(14),
            text_color=Colors.TEXT_SECONDARY
        )
        self.header_title.grid(row=0, column=1, sticky="w", padx=(0, 10))

    # ================= SIDEBAR =================
    def create_sidebar(self):
        self.sidebar = ctk.CTkFrame(
            self, width=240, corner_radius=0,
            fg_color=Colors.SIDEBAR_BG,
            border_width=0
        )
        self.sidebar.grid(row=1, column=0, sticky="ns")
        self.sidebar.grid_propagate(False)

        # Separator line at top
        ctk.CTkFrame(
            self.sidebar, height=1,
            fg_color=Colors.BORDER
        ).pack(fill="x")

        # Nav section label
        ctk.CTkLabel(
            self.sidebar,
            text="NAVIGATION",
            font=get_system_font(10, "bold"),
            text_color=Colors.TEXT_DISABLED,
            anchor="w"
        ).pack(fill="x", padx=20, pady=(20, 8))

        self.nav_buttons = {}
        self.nav_indicators = {}
        self.add_nav("home", "🏠  Home", self.show_home)
        self.add_nav("accounts", "🔐  GitHub Accounts", self.show_accounts)
        self.add_nav("repos", "📦  GitHub Repos", self.show_repos_page)
        self.add_nav("upload", "🚀  Upload Project", self.show_upload)
        self.add_nav("file_upload", "📄  Upload File", self.show_file_upload)
        self.add_nav("create", "📁  Create File/Folder", self.show_create)

        # Separator
        ctk.CTkFrame(
            self.sidebar, height=1,
            fg_color=Colors.BORDER
        ).pack(fill="x", padx=16, pady=12)

        # Tools section
        ctk.CTkLabel(
            self.sidebar,
            text="TOOLS",
            font=get_system_font(10, "bold"),
            text_color=Colors.TEXT_DISABLED,
            anchor="w"
        ).pack(fill="x", padx=20, pady=(4, 8))

        self.add_nav("chat", "💬  AI Chat", self.show_chat)
        self.add_nav("help", "📘  Help & Guide", self.show_help)

    def add_nav(self, key, text, command):
        wrapper = ctk.CTkFrame(self.sidebar, fg_color="transparent", height=38)
        wrapper.pack(fill="x", padx=(4, 12), pady=1)
        wrapper.pack_propagate(False)

        # Left accent indicator (hidden by default)
        indicator = ctk.CTkFrame(wrapper, width=3, corner_radius=2, fg_color="transparent")
        indicator.pack(side="left", fill="y", padx=(0, 0))

        btn = ctk.CTkButton(
            wrapper,
            text=text,
            height=36,
            corner_radius=8,
            font=get_system_font(13),
            fg_color="transparent",
            hover_color=Colors.SIDEBAR_HOVER,
            text_color=Colors.TEXT_SECONDARY,
            anchor="w",
            command=lambda: self._nav_click(key, command)
        )
        btn.pack(side="left", fill="both", expand=True, padx=(2, 0))
        self.nav_buttons[key] = btn
        self.nav_indicators[key] = indicator

    def _nav_click(self, key, command):
        # Reset all nav buttons
        for k, btn in self.nav_buttons.items():
            btn.configure(
                fg_color="transparent",
                text_color=Colors.TEXT_SECONDARY
            )
            self.nav_indicators[k].configure(fg_color="transparent")
        # Highlight active — left accent stripe + background
        self.nav_buttons[key].configure(
            fg_color=Colors.SIDEBAR_ACTIVE,
            text_color=Colors.ACCENT_LIGHT
        )
        self.nav_indicators[key].configure(fg_color=Colors.ACCENT)
        self.active_nav = key
        command()

    # ================= STATUS BAR =================
    def create_statusbar(self):
        status_bar = ctk.CTkFrame(
            self, height=28, corner_radius=0,
            fg_color=Colors.BG_SECONDARY
        )
        status_bar.grid(row=2, column=0, columnspan=2, sticky="ew")

        self.status = ctk.CTkLabel(
            status_bar,
            text="Ready",
            font=get_system_font(11),
            text_color=Colors.TEXT_MUTED,
            anchor="w"
        )
        self.status.pack(side="left", padx=16, pady=3)

        ctk.CTkLabel(
            status_bar,
            text="Avex v1.0.0",
            font=get_system_font(10),
            text_color=Colors.TEXT_DISABLED,
            anchor="e"
        ).pack(side="right", padx=16, pady=3)

    # ================= PAGE RESET =================
    def reset_page(self, title, direction="left"):
        self._hide_loading_overlay()
        for widget in self.page_container.winfo_children():
            if widget != self.page:
                widget.destroy()
        
        new_page = ScrollPage(self.page_container)
        self.animator.slide_to(new_page, direction, on_complete=lambda: self._cleanup_old_page())
        
        self.old_page = self.page
        self.page = new_page
        self.header_title.configure(text=title)
    
    def _cleanup_old_page(self):
        if hasattr(self, 'old_page') and self.old_page:
            try:
                self.old_page.destroy()
            except:
                pass
            self.old_page = None

    # ================= HELPER: Section Card =================
    def _card(self, parent, **kwargs):
        """Create a styled card frame"""
        return ctk.CTkFrame(
            parent,
            fg_color=Colors.BG_SECONDARY,
            corner_radius=12,
            border_width=1,
            border_color=Colors.BORDER,
            **kwargs
        )

    def _page_header(self, parent, title, subtitle=""):
        """Create a consistent page header"""
        ctk.CTkLabel(
            parent,
            text=title,
            font=get_system_font(24, "bold"),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 4))
        if subtitle:
            ctk.CTkLabel(
                parent,
                text=subtitle,
                font=get_system_font(13),
                text_color=Colors.TEXT_MUTED,
                anchor="w"
            ).pack(fill="x", pady=(0, 20))

    def _action_button(self, parent, text, command, icon="", color=None, **kwargs):
        """Create a styled action button"""
        return ctk.CTkButton(
            parent,
            text=f"{icon}  {text}" if icon else text,
            height=46,
            corner_radius=10,
            font=get_system_font(14, "bold"),
            fg_color=color or Colors.ACCENT,
            hover_color=Colors.ACCENT_HOVER,
            command=command,
            **kwargs
        )

    # ================= LOADING OVERLAY =================
    def _show_loading_overlay(self, message="Loading...", submessage="Please wait..."):
        """Show a professional loading overlay with percentage progress"""
        self._hide_loading_overlay()  # Clean up any existing overlay

        self._loading_overlay = ctk.CTkFrame(
            self.page_container, fg_color=Colors.BG_PRIMARY
        )
        self._loading_overlay.place(relx=0, rely=0, relwidth=1, relheight=1)

        center = ctk.CTkFrame(self._loading_overlay, fg_color="transparent")
        center.place(relx=0.5, rely=0.4, anchor="center")

        card = ctk.CTkFrame(
            center, fg_color=Colors.BG_SECONDARY,
            corner_radius=16, border_width=1, border_color=Colors.BORDER
        )
        card.pack()

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=52, pady=40)

        # Animated spinner
        self._loading_spinner_label = ctk.CTkLabel(
            inner, text="\u2819",
            font=get_system_font(30), text_color=Colors.ACCENT
        )
        self._loading_spinner_label.pack(pady=(0, 16))

        self._loading_message = ctk.CTkLabel(
            inner, text=message,
            font=get_system_font(17, "bold"),
            text_color=Colors.TEXT_PRIMARY
        )
        self._loading_message.pack(pady=(0, 6))

        self._loading_submessage = ctk.CTkLabel(
            inner, text=submessage,
            font=get_system_font(12),
            text_color=Colors.TEXT_MUTED
        )
        self._loading_submessage.pack(pady=(0, 8))

        # Percentage label
        self._loading_percent = ctk.CTkLabel(
            inner, text="0%",
            font=get_system_font(18, "bold"),
            text_color=Colors.ACCENT
        )
        self._loading_percent.pack(pady=(0, 10))

        # Determinate progress bar
        self._loading_bar = ctk.CTkProgressBar(
            inner, width=300, height=6,
            progress_color=Colors.ACCENT,
            fg_color=Colors.BG_TERTIARY,
            corner_radius=3, mode="determinate"
        )
        self._loading_bar.pack()
        self._loading_bar.set(0)

        self._spinner_active = True
        self._spinner_idx = 0
        self._loading_progress_value = 0
        self._loading_progress_target = 0
        self._animate_spinner()
        self._animate_progress()

    def _animate_spinner(self):
        """Braille-dot spinner animation"""
        if not self._spinner_active:
            return
        frames = "\u280B\u2819\u2839\u2838\u283C\u2834\u2826\u2827\u2807\u280F"
        self._spinner_idx = (self._spinner_idx + 1) % len(frames)
        try:
            self._loading_spinner_label.configure(text=frames[self._spinner_idx])
            self.after(80, self._animate_spinner)
        except Exception:
            self._spinner_active = False

    def _animate_progress(self):
        """Smoothly animate the progress bar toward target value"""
        if not self._spinner_active:
            return
        try:
            current = self._loading_progress_value
            target = self._loading_progress_target
            if current < target:
                # Ease toward target
                current = min(current + 1, target)
                self._loading_progress_value = current
                self._loading_bar.set(current / 100.0)
                self._loading_percent.configure(text=f"{int(current)}%")
            self.after(30, self._animate_progress)
        except Exception:
            pass

    def _set_loading_progress(self, percent):
        """Set the target progress percentage (0-100) for the loading overlay"""
        self._loading_progress_target = min(int(percent), 100)

    def _update_loading_submessage(self, text):
        """Update the sub-message text on the loading overlay"""
        try:
            if hasattr(self, '_loading_submessage') and self._loading_submessage:
                self._loading_submessage.configure(text=text)
        except Exception:
            pass

    def _update_loading_message(self, text):
        """Update the main title text on the loading overlay"""
        try:
            if hasattr(self, '_loading_message') and self._loading_message:
                self._loading_message.configure(text=text)
        except Exception:
            pass

    def _hide_loading_overlay(self):
        """Remove loading overlay"""
        self._spinner_active = False
        if hasattr(self, '_loading_overlay') and self._loading_overlay:
            try:
                self._loading_overlay.destroy()
            except Exception:
                pass
            self._loading_overlay = None

    def _run_async(self, task, loading_message, on_success=None, on_error=None, submessage=""):
        """Run a blocking task in a background thread with loading overlay and progress"""
        self._show_loading_overlay(loading_message, submessage or "Please wait...")

        # Simulate progress so user sees movement even for tasks that don't report progress
        self._auto_progress_active = True

        def auto_progress():
            """Gradually increase progress bar to ~85% while task is running"""
            if not self._auto_progress_active:
                return
            current = getattr(self, '_loading_progress_target', 0)
            if current < 85:
                self._set_loading_progress(current + 2)
            try:
                self.after(400, auto_progress)
            except Exception:
                pass

        self.after(300, auto_progress)

        def worker():
            try:
                result = task()
                self._auto_progress_active = False
                self.after(0, lambda: self._set_loading_progress(100))
                # Small delay so user sees 100% before overlay closes
                time.sleep(0.4)
                self.after(0, lambda: _finish(result, None))
            except Exception as e:
                self._auto_progress_active = False
                # Capture error text NOW — Python 3 deletes 'e' after the
                # except block, so the lambda must not reference 'e' directly.
                # Extract stderr from CalledProcessError for better diagnostics
                import subprocess as _sp
                if isinstance(e, _sp.CalledProcessError):
                    detail = (e.stderr or e.stdout or "").strip()
                    _err = detail if detail else str(e)
                elif isinstance(e, RuntimeError):
                    _err = str(e)
                else:
                    _err = str(e)
                self.after(0, lambda: _finish(None, _err))

        def _finish(result, error):
            self._hide_loading_overlay()
            if error:
                if on_error:
                    on_error(error)
                else:
                    self.show_notification(f"\u274C Error: {error}", "error")
            else:
                if on_success:
                    on_success(result)

        threading.Thread(target=worker, daemon=True).start()

    # ================= PAGES =================
    def show_home(self):
        self.reset_page("Home")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        # Hero section with accent background
        hero = ctk.CTkFrame(content, fg_color=Colors.ACCENT_SUBTLE, corner_radius=16)
        hero.pack(fill="x", pady=(0, 24))
        hero_inner = ctk.CTkFrame(hero, fg_color="transparent")
        hero_inner.pack(fill="x", padx=28, pady=24)

        ctk.CTkLabel(
            hero_inner,
            text="Welcome back 👋",
            font=get_system_font(26, "bold"),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(
            hero_inner,
            text="Your private developer workspace — secure, offline & cross-platform",
            font=get_system_font(13),
            text_color=Colors.TEXT_SECONDARY,
            anchor="w"
        ).pack(fill="x")

        # Quick Stats Row
        stats_row = ctk.CTkFrame(content, fg_color="transparent")
        stats_row.pack(fill="x", pady=(0, 24))
        stats_row.grid_columnconfigure((0, 1, 2), weight=1)

        accounts = get_accounts()
        stats = [
            ("🔐", "GitHub Accounts", str(len(accounts)), Colors.ACCENT),
            ("💬", "AI Engine", "Ready" if is_ollama_installed() else "Not Setup", Colors.SUCCESS if is_ollama_installed() else Colors.WARNING),
            ("🛡️", "Security", "Offline Mode", Colors.SUCCESS),
        ]

        for i, (icon, label, value, color) in enumerate(stats):
            card = self._card(stats_row)
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0 if i == 2 else 6), pady=0)

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=20, pady=16)

            ctk.CTkLabel(
                inner, text=f"{icon}  {label}",
                font=get_system_font(11),
                text_color=Colors.TEXT_MUTED, anchor="w"
            ).pack(fill="x")

            ctk.CTkLabel(
                inner, text=value,
                font=get_system_font(20, "bold"),
                text_color=color, anchor="w"
            ).pack(fill="x", pady=(6, 0))

        # Quick Actions header
        ctk.CTkLabel(
            content,
            text="Quick Actions",
            font=get_system_font(16, "bold"),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 12))

        actions = [
            ("🚀", "Upload Project to GitHub", "Push a local project to a new or existing GitHub repository", self.show_upload, Colors.ACCENT_SUBTLE),
            ("📦", "View GitHub Repositories", "Browse and manage your connected GitHub repos", self.show_repos_page, Colors.SUCCESS_SUBTLE),
            ("💬", "Chat with AI", "Ask questions, get code help, and more — fully offline", self.show_chat, Colors.ACCENT_DIM),
        ]

        for icon, title, desc, command, icon_bg in actions:
            card = self._card(content)
            card.pack(fill="x", pady=4)
            card.configure(cursor="hand2")

            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(fill="x", padx=20, pady=16)

            # Colored icon circle
            icon_frame = ctk.CTkFrame(inner, width=40, height=40, corner_radius=20, fg_color=icon_bg)
            icon_frame.pack(side="left", padx=(0, 14))
            icon_frame.pack_propagate(False)
            ctk.CTkLabel(icon_frame, text=icon, font=get_system_font(16)).pack(expand=True)

            left = ctk.CTkFrame(inner, fg_color="transparent")
            left.pack(side="left", fill="x", expand=True)

            ctk.CTkLabel(
                left, text=title,
                font=get_system_font(14, "bold"),
                text_color=Colors.TEXT_PRIMARY, anchor="w"
            ).pack(fill="x")

            ctk.CTkLabel(
                left, text=desc,
                font=get_system_font(12),
                text_color=Colors.TEXT_MUTED, anchor="w"
            ).pack(fill="x", pady=(2, 0))

            arrow_btn = ctk.CTkButton(
                inner, text="→", width=36, height=36,
                corner_radius=18, font=get_system_font(16, "bold"),
                fg_color=Colors.BG_TERTIARY, hover_color=Colors.ACCENT,
                text_color=Colors.TEXT_SECONDARY,
                command=command
            )
            arrow_btn.pack(side="right")

            # Make card clickable
            for w in [card, inner, left]:
                w.bind("<Button-1>", lambda e, c=command: c())

    def show_accounts(self):
        self.reset_page("GitHub Accounts")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        self._page_header(content, "GitHub Accounts", "Manage your connected GitHub accounts securely")

        # Add account button
        self._action_button(
            content, "Add GitHub Account", self.add_account_flow, icon="➕"
        ).pack(fill="x", pady=(0, 20))

        # Account list
        accounts = get_accounts()
        if accounts:
            ctk.CTkLabel(
                content,
                text=f"SAVED ACCOUNTS ({len(accounts)})",
                font=get_system_font(11, "bold"),
                text_color=Colors.TEXT_DISABLED,
                anchor="w"
            ).pack(fill="x", pady=(0, 10))

            for idx, username in accounts:
                card = self._card(content)
                card.pack(fill="x", pady=3)

                inner = ctk.CTkFrame(card, fg_color="transparent")
                inner.pack(fill="x", padx=18, pady=14)

                # Avatar circle + name
                left = ctk.CTkFrame(inner, fg_color="transparent")
                left.pack(side="left")

                avatar = ctk.CTkFrame(
                    left, width=36, height=36,
                    corner_radius=18, fg_color=Colors.ACCENT_SUBTLE
                )
                avatar.pack(side="left", padx=(0, 12))
                avatar.pack_propagate(False)
                ctk.CTkLabel(
                    avatar, text=username[0].upper(),
                    font=get_system_font(14, "bold"),
                    text_color=Colors.ACCENT_LIGHT
                ).pack(expand=True)

                ctk.CTkLabel(
                    left, text=username,
                    font=get_system_font(14),
                    text_color=Colors.TEXT_PRIMARY
                ).pack(side="left")

                # Delete button
                ctk.CTkButton(
                    inner, text="Remove", width=80, height=30,
                    corner_radius=8, font=get_system_font(11),
                    fg_color=Colors.BG_TERTIARY,
                    hover_color=Colors.ERROR,
                    text_color=Colors.TEXT_SECONDARY,
                    command=lambda i=idx: self.delete_account_flow(i)
                ).pack(side="right")
        else:
            # Empty state
            empty_card = self._card(content)
            empty_card.pack(fill="x", pady=4)
            
            ctk.CTkLabel(
                empty_card,
                text="No GitHub accounts connected yet",
                font=get_system_font(14),
                text_color=Colors.TEXT_MUTED
            ).pack(pady=30)

    def show_repos_page(self):
        self.reset_page("GitHub Repositories")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        self._page_header(content, "GitHub Repositories", "Browse and manage your GitHub repositories")

        self._action_button(
            content, "Fetch Repositories", self.fetch_repos_flow, icon="📦"
        ).pack(fill="x", pady=(0, 16))

        # Container for repo cards
        self.repos_container = ctk.CTkFrame(content, fg_color="transparent")
        self.repos_container.pack(fill="x", pady=(0, 0))

    def show_upload(self):
        self.reset_page("Upload Project")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        self._page_header(content, "Upload Project", "Push a local project folder to GitHub — works on Linux, Windows & macOS")

        # Step indicators
        steps_frame = ctk.CTkFrame(content, fg_color="transparent")
        steps_frame.pack(fill="x", pady=(0, 20))
        steps_frame.grid_columnconfigure((0, 1, 2), weight=1)

        steps = [
            ("1", "Select Account", "Choose a GitHub account"),
            ("2", "Name Repository", "Enter a repository name"),
            ("3", "Upload Files", "Select folder & push to GitHub"),
        ]

        for i, (num, title, desc) in enumerate(steps):
            step_card = ctk.CTkFrame(steps_frame, fg_color=Colors.BG_SECONDARY, corner_radius=10)
            step_card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0 if i == 2 else 4))

            inner = ctk.CTkFrame(step_card, fg_color="transparent")
            inner.pack(padx=14, pady=14)

            # Step number badge
            badge = ctk.CTkFrame(inner, width=28, height=28, corner_radius=14, fg_color=Colors.ACCENT)
            badge.pack()
            badge.pack_propagate(False)
            ctk.CTkLabel(badge, text=num, font=get_system_font(12, "bold"), text_color="#FFFFFF").pack(expand=True)

            ctk.CTkLabel(
                inner, text=title, font=get_system_font(12, "bold"),
                text_color=Colors.TEXT_PRIMARY
            ).pack(pady=(6, 2))

            ctk.CTkLabel(
                inner, text=desc, font=get_system_font(10),
                text_color=Colors.TEXT_MUTED
            ).pack()

        # Info card
        info_card = self._card(content)
        info_card.pack(fill="x", pady=(0, 20))
        
        info_inner = ctk.CTkFrame(info_card, fg_color="transparent")
        info_inner.pack(fill="x", padx=20, pady=16)

        ctk.CTkLabel(
            info_inner,
            text="ℹ️  How it works",
            font=get_system_font(13, "bold"),
            text_color=Colors.ACCENT_LIGHT, anchor="w"
        ).pack(fill="x")

        ctk.CTkLabel(
            info_inner,
            text="Select a project folder → A new repository will be created → All files uploaded automatically\n"
                 "• Git auto-installed if missing  •  Large files (>100 MB) auto-excluded  •  Tokens stored locally only",
            font=get_system_font(12),
            text_color=Colors.TEXT_MUTED, anchor="w",
            wraplength=650, justify="left"
        ).pack(fill="x", pady=(6, 0))

        self._action_button(
            content, "Select Project Folder", self.upload_project_flow, icon="🚀"
        ).pack(fill="x")

    def show_file_upload(self):
        self.reset_page("Upload File")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        self._page_header(content, "Upload File", "Upload a single file to an existing GitHub repository")

        self._action_button(
            content, "Select File to Upload", self.upload_file_flow, icon="📄"
        ).pack(fill="x")

    def show_create(self):
        self.reset_page("Create File/Folder")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        self._page_header(content, "Create in Repository", "Create a new file or folder in an existing GitHub repository")

        btn_row = ctk.CTkFrame(content, fg_color="transparent")
        btn_row.pack(fill="x")
        btn_row.grid_columnconfigure((0, 1), weight=1)

        # Folder card
        folder_card = self._card(btn_row)
        folder_card.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        folder_card.configure(cursor="hand2")
        
        f_inner = ctk.CTkFrame(folder_card, fg_color="transparent")
        f_inner.pack(padx=20, pady=24)
        
        ctk.CTkLabel(f_inner, text="📁", font=get_system_font(28)).pack()
        ctk.CTkLabel(
            f_inner, text="Create Folder",
            font=get_system_font(14, "bold"),
            text_color=Colors.TEXT_PRIMARY
        ).pack(pady=(8, 4))
        ctk.CTkLabel(
            f_inner, text="Add a new folder to your repo",
            font=get_system_font(11), text_color=Colors.TEXT_MUTED
        ).pack()
        ctk.CTkButton(
            f_inner, text="Create", width=100, height=34,
            corner_radius=8, font=get_system_font(12, "bold"),
            fg_color=Colors.ACCENT, hover_color=Colors.ACCENT_HOVER,
            command=self.create_folder_flow
        ).pack(pady=(12, 0))

        # File card  
        file_card = self._card(btn_row)
        file_card.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        file_card.configure(cursor="hand2")
        
        fi_inner = ctk.CTkFrame(file_card, fg_color="transparent")
        fi_inner.pack(padx=20, pady=24)
        
        ctk.CTkLabel(fi_inner, text="📄", font=get_system_font(28)).pack()
        ctk.CTkLabel(
            fi_inner, text="Create File",
            font=get_system_font(14, "bold"),
            text_color=Colors.TEXT_PRIMARY
        ).pack(pady=(8, 4))
        ctk.CTkLabel(
            fi_inner, text="Add a new file to your repo",
            font=get_system_font(11), text_color=Colors.TEXT_MUTED
        ).pack()
        ctk.CTkButton(
            fi_inner, text="Create", width=100, height=34,
            corner_radius=8, font=get_system_font(12, "bold"),
            fg_color=Colors.ACCENT, hover_color=Colors.ACCENT_HOVER,
            command=self.create_file_flow
        ).pack(pady=(12, 0))

    def show_chat(self):
        self.reset_page("AI Chat")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="both", expand=True, padx=36, pady=(24, 8))

        # Ollama status banner
        ollama_installed = is_ollama_installed()
        
        status_card = self._card(content)
        status_card.pack(fill="x", pady=(0, 12))
        
        status_inner = ctk.CTkFrame(status_card, fg_color="transparent")
        status_inner.pack(fill="x", padx=18, pady=12)

        if ollama_installed:
            status_text = "✅  Ollama AI Engine — Installed & Ready"
            status_color = Colors.SUCCESS
            btn_text = "Reinstall"
            btn_fg = Colors.BG_TERTIARY
            btn_hover = Colors.BG_HOVER
        else:
            status_text = "⚠️  Ollama AI Engine — Not Installed"
            status_color = Colors.WARNING
            btn_text = "Setup Now"
            btn_fg = Colors.SUCCESS
            btn_hover = Colors.SUCCESS_HOVER

        ctk.CTkLabel(
            status_inner, text=status_text,
            font=get_system_font(13, "bold"),
            text_color=status_color
        ).pack(side="left")

        ctk.CTkButton(
            status_inner, text=btn_text, width=100, height=30,
            corner_radius=8, font=get_system_font(11),
            fg_color=btn_fg, hover_color=btn_hover,
            command=self.install_ollama_flow
        ).pack(side="right")

        if not ollama_installed:
            self.show_ollama_setup_prompt(content)
            return

        # Chat messages area (scrollable, bubble-based)
        self.chat_scroll = ctk.CTkScrollableFrame(
            content, corner_radius=12,
            fg_color=Colors.BG_SECONDARY,
            border_width=1, border_color=Colors.BORDER,
            scrollbar_button_color=Colors.BG_TERTIARY,
            scrollbar_button_hover_color=Colors.BG_HOVER,
        )
        self.chat_scroll.pack(fill="both", expand=True, pady=(0, 10))
        self._chat_ready = True

        # Input bar
        input_frame = ctk.CTkFrame(
            content, height=56, corner_radius=12,
            fg_color=Colors.BG_SECONDARY,
            border_width=1, border_color=Colors.BORDER
        )
        input_frame.pack(fill="x", pady=(0, 4))
        input_frame.grid_columnconfigure(0, weight=1)

        self.chat_input = ctk.CTkEntry(
            input_frame,
            placeholder_text="Type a message or command...",
            height=44, corner_radius=8,
            font=get_system_font(13),
            fg_color="transparent",
            border_width=0,
            text_color=Colors.TEXT_PRIMARY,
            placeholder_text_color=Colors.TEXT_MUTED
        )
        self.chat_input.grid(row=0, column=0, padx=(14, 6), pady=6, sticky="ew")
        self.chat_input.bind("<Return>", self.process_chat_input)

        self.chat_send_btn = ctk.CTkButton(
            input_frame, text="Send  ➤", height=38, width=100,
            corner_radius=8, font=get_system_font(13, "bold"),
            fg_color=Colors.ACCENT, hover_color=Colors.ACCENT_HOVER,
            command=self.process_chat_input
        )
        self.chat_send_btn.grid(row=0, column=1, padx=(0, 8), pady=6)

        # Welcome message
        self._chat_welcome()

    def _chat_welcome(self):
        """Show styled welcome message in chat"""
        if not hasattr(self, 'chat_scroll'):
            return
        welcome = ctk.CTkFrame(self.chat_scroll, fg_color=Colors.ACCENT_SUBTLE, corner_radius=12)
        welcome.pack(fill="x", padx=16, pady=(12, 4))
        inner = ctk.CTkFrame(welcome, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)
        ctk.CTkLabel(
            inner, text="👋  Welcome to AVEX Chat",
            font=get_system_font(15, "bold"),
            text_color=Colors.ACCENT_LIGHT, anchor="w"
        ).pack(fill="x")
        ctk.CTkLabel(
            inner,
            text="Ask me anything, or try commands like:\n"
                 "  •  remember my name is [name]\n"
                 "  •  what is my name\n"
                 "  •  remind me in 10 minutes\n"
                 "  •  show my last project",
            font=get_system_font(12),
            text_color=Colors.TEXT_SECONDARY, anchor="w", justify="left"
        ).pack(fill="x", pady=(6, 0))

    def show_ollama_setup_prompt(self, content):
        """Setup prompt when Ollama not installed"""
        for widget in content.winfo_children():
            widget.destroy()

        setup_card = self._card(content)
        setup_card.pack(fill="x", pady=(0, 16))

        inner = ctk.CTkFrame(setup_card, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=24)

        ctk.CTkLabel(
            inner, text="🤖  AI Chat Setup Required",
            font=get_system_font(20, "bold"),
            text_color=Colors.TEXT_PRIMARY, anchor="w"
        ).pack(fill="x", pady=(0, 16))

        # Benefits
        benefits_frame = ctk.CTkFrame(inner, fg_color=Colors.ACCENT_SUBTLE, corner_radius=8)
        benefits_frame.pack(fill="x", pady=(0, 16))
        
        benefits = [
            "✨  100% Private — No data sent to external servers",
            "⚡  Fast responses with Phi-3 AI model",
            "📡  Works completely offline once installed",
        ]
        for b in benefits:
            ctk.CTkLabel(
                benefits_frame, text=b,
                font=get_system_font(12),
                text_color=Colors.ACCENT_LIGHT, anchor="w"
            ).pack(fill="x", padx=16, pady=(8, 0))
        ctk.CTkFrame(benefits_frame, fg_color="transparent", height=8).pack()  # spacer

        # Requirements
        ctk.CTkLabel(
            inner, text="System Requirements",
            font=get_system_font(13, "bold"),
            text_color=Colors.TEXT_SECONDARY, anchor="w"
        ).pack(fill="x", pady=(0, 6))

        reqs = [
            "•  RAM: 4GB minimum (8GB recommended)",
            "•  Disk: ~5GB for Ollama + Phi-3 model",
            "•  OS: Windows 10+, macOS 11+, or Linux",
            "•  Time: 3-5 minutes (internet required for first setup)",
        ]
        for r in reqs:
            ctk.CTkLabel(
                inner, text=r,
                font=get_system_font(12),
                text_color=Colors.TEXT_MUTED, anchor="w"
            ).pack(fill="x", pady=1)

        # Button row
        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack(fill="x", pady=(20, 0))

        ctk.CTkButton(
            btn_row, text="Setup AI Chat Now", height=42, width=180,
            corner_radius=10, font=get_system_font(14, "bold"),
            fg_color=Colors.SUCCESS, hover_color=Colors.SUCCESS_HOVER,
            command=self.install_ollama_flow
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row, text="Cancel", height=42, width=100,
            corner_radius=10, font=get_system_font(13),
            fg_color=Colors.BG_TERTIARY, hover_color=Colors.BG_HOVER,
            command=self.show_home
        ).pack(side="left")

    def install_ollama_flow(self):
        """Installation progress page with real percentage progress, elapsed timer, and cancel support"""
        self.reset_page("AI Chat Setup")

        # Create a cancellation event
        self._install_cancel_event = threading.Event()
        set_cancel_event(self._install_cancel_event)
        self._install_start_time = time.time()
        self._install_timer_active = True

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        card = self._card(content)
        card.pack(fill="x")

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=30, pady=30)

        # Animated spinner icon
        spinner_label = ctk.CTkLabel(
            inner, text="⏳",
            font=get_system_font(32)
        )
        spinner_label.pack(pady=(0, 12))

        status_label = ctk.CTkLabel(
            inner, text="Preparing installation...",
            font=get_system_font(18, "bold"),
            text_color=Colors.TEXT_PRIMARY
        )
        status_label.pack(pady=(0, 8))

        progress_label = ctk.CTkLabel(
            inner, text="Starting AI engine setup — this may take a few minutes...",
            font=get_system_font(13),
            text_color=Colors.TEXT_MUTED
        )
        progress_label.pack(pady=(0, 8))

        # Percentage label
        percent_label = ctk.CTkLabel(
            inner, text="0%",
            font=get_system_font(22, "bold"),
            text_color=Colors.ACCENT
        )
        percent_label.pack(pady=(0, 12))

        # Determinate progress bar
        progress_bar = ctk.CTkProgressBar(
            inner, width=400, height=8,
            progress_color=Colors.ACCENT,
            fg_color=Colors.BG_TERTIARY,
            corner_radius=4, mode="determinate"
        )
        progress_bar.pack(pady=(0, 12))
        progress_bar.set(0)

        # Step indicator
        step_label = ctk.CTkLabel(
            inner, text="Step 1 of 4 — Downloading...",
            font=get_system_font(11),
            text_color=Colors.TEXT_MUTED
        )
        step_label.pack(pady=(0, 4))

        # Elapsed time label
        elapsed_label = ctk.CTkLabel(
            inner, text="Elapsed: 0s",
            font=get_system_font(11),
            text_color=Colors.TEXT_MUTED
        )
        elapsed_label.pack(pady=(0, 4))

        # Activity indicator (animated dots to show it's alive)
        activity_label = ctk.CTkLabel(
            inner, text="Working ●○○",
            font=get_system_font(11),
            text_color=Colors.ACCENT
        )
        activity_label.pack(pady=(0, 16))

        # Cancel button
        cancel_btn = ctk.CTkButton(
            inner, text="Cancel Installation", height=40, width=180,
            corner_radius=10, font=get_system_font(13, "bold"),
            fg_color=Colors.ERROR, hover_color="#c0392b",
            command=self._cancel_ollama_install
        )
        cancel_btn.pack()
        self._install_cancel_btn = cancel_btn

        step_names = {
            1: "Downloading AI engine",
            2: "Installing AI engine",
            3: "Downloading AI model",
            4: "Finalizing setup",
        }

        # Elapsed time + activity animation
        self._activity_frame = 0
        activity_frames = [
            "Working ●○○", "Working ○●○", "Working ○○●",
            "Working ●●○", "Working ○●●", "Working ●○●",
        ]

        def tick_timer():
            if not self._install_timer_active:
                return
            try:
                elapsed = int(time.time() - self._install_start_time)
                mins, secs = divmod(elapsed, 60)
                if mins > 0:
                    elapsed_label.configure(text=f"Elapsed: {mins}m {secs}s")
                else:
                    elapsed_label.configure(text=f"Elapsed: {secs}s")
                self._activity_frame = (self._activity_frame + 1) % len(activity_frames)
                activity_label.configure(text=activity_frames[self._activity_frame])
                self.after(500, tick_timer)
            except Exception:
                pass

        self.after(500, tick_timer)

        def update_progress_bar(percent, step):
            try:
                self.after(0, lambda: progress_bar.set(percent / 100.0))
                self.after(0, lambda: percent_label.configure(text=f"{int(percent)}%"))
                name = step_names.get(step, "")
                self.after(0, lambda: step_label.configure(
                    text=f"Step {step} of 4 — {name}"
                ))
                if percent >= 100:
                    self.after(0, lambda: spinner_label.configure(text="✅"))
                    self.after(0, lambda: cancel_btn.pack_forget())
                    self.after(0, lambda: activity_label.configure(text="Complete!",
                              text_color=Colors.SUCCESS))
                    self._install_timer_active = False
            except Exception:
                pass

        def update_status(message):
            try:
                self.after(0, lambda: progress_label.configure(text=message))
            except Exception:
                pass

        def run_install():
            setup_result = {"error": None, "cancelled": False}
            try:
                ensure_ollama_ready(
                    status_callback=update_status,
                    progress_callback=update_progress_bar
                )
            except RuntimeError as e:
                if "cancelled" in str(e).lower():
                    setup_result["cancelled"] = True
                else:
                    setup_result["error"] = str(e)
            except Exception as e:
                setup_result["error"] = str(e)

            self._install_timer_active = False

            if setup_result["cancelled"]:
                self.after(0, lambda: self._handle_install_cancelled())
            elif setup_result["error"]:
                self.after(0, lambda: self.show_install_error(setup_result["error"]))
            else:
                self.after(0, lambda: self.show_install_success())

        threading.Thread(target=run_install, daemon=True).start()

    def _cancel_ollama_install(self):
        """Cancel the ongoing Ollama installation — kills active subprocess immediately"""
        if hasattr(self, '_install_cancel_event'):
            self._install_cancel_event.set()
        # Kill whatever subprocess is blocking right now
        kill_active_process()
        self._install_timer_active = False
        if hasattr(self, '_install_cancel_btn'):
            try:
                self._install_cancel_btn.configure(
                    text="Cancelling...", state="disabled",
                    fg_color=Colors.BG_TERTIARY
                )
            except Exception:
                pass

    def _handle_install_cancelled(self):
        """Handle post-cancellation cleanup and UI"""
        self.reset_page("Installation Cancelled")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        card = self._card(content)
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=30, pady=30)

        ctk.CTkLabel(inner, text="🚫", font=get_system_font(32)).pack(pady=(0, 12))
        ctk.CTkLabel(
            inner, text="Installation Cancelled",
            font=get_system_font(20, "bold"), text_color=Colors.WARNING
        ).pack(pady=(0, 8))

        cleanup_label = ctk.CTkLabel(
            inner, text="Cleaning up partial installation...",
            font=get_system_font(13), text_color=Colors.TEXT_MUTED,
            justify="center", wraplength=500
        )
        cleanup_label.pack(pady=(0, 20))

        # Run cleanup in background
        def cleanup():
            try:
                uninstall_ollama()
            except Exception:
                pass
            self.after(0, lambda: _cleanup_done())

        def _cleanup_done():
            try:
                cleanup_label.configure(
                    text="Cleanup complete. You can reinstall anytime by clicking AI Chat."
                )
            except Exception:
                pass

        threading.Thread(target=cleanup, daemon=True).start()

        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack(fill="x", pady=(10, 0))

        ctk.CTkButton(
            btn_row, text="Retry Installation", height=42, width=170,
            corner_radius=10, font=get_system_font(14, "bold"),
            fg_color=Colors.SUCCESS, hover_color=Colors.SUCCESS_HOVER,
            command=self.install_ollama_flow
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row, text="Back to Home", height=42, width=140,
            corner_radius=10, font=get_system_font(13),
            fg_color=Colors.BG_TERTIARY, hover_color=Colors.BG_HOVER,
            command=self.show_home
        ).pack(side="left")

    def show_install_error(self, error_msg):
        self.reset_page("Setup Failed")
        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        card = self._card(content)
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=30, pady=30)

        ctk.CTkLabel(inner, text="❌", font=get_system_font(32)).pack(pady=(0, 12))
        ctk.CTkLabel(
            inner, text="Setup Failed",
            font=get_system_font(20, "bold"), text_color=Colors.ERROR
        ).pack(pady=(0, 8))
        detail = error_msg
        if "internet" not in error_msg.lower() and "manually" not in error_msg.lower():
            detail += "\n\nPlease check your internet connection and try again."
        ctk.CTkLabel(
            inner, text=detail,
            font=get_system_font(13), text_color=Colors.TEXT_MUTED,
            justify="center", wraplength=500
        ).pack(pady=(0, 20))
        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack(pady=(0, 0))
        ctk.CTkButton(
            btn_row, text="Retry Setup", height=40, width=140,
            corner_radius=10, font=get_system_font(13, "bold"),
            fg_color=Colors.SUCCESS, hover_color=Colors.SUCCESS_HOVER,
            command=self.install_ollama_flow
        ).pack(side="left", padx=(0, 10))
        ctk.CTkButton(
            btn_row, text="Back to Home", height=40, width=140,
            corner_radius=10, font=get_system_font(13),
            fg_color=Colors.BG_TERTIARY, hover_color=Colors.BG_HOVER,
            command=self.show_home
        ).pack(side="left")

    def show_install_success(self):
        self.reset_page("Setup Complete")
        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        card = self._card(content)
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=30, pady=30)

        ctk.CTkLabel(inner, text="✅", font=get_system_font(32)).pack(pady=(0, 12))
        ctk.CTkLabel(
            inner, text="Setup Complete!",
            font=get_system_font(20, "bold"), text_color=Colors.SUCCESS
        ).pack(pady=(0, 8))
        ctk.CTkLabel(
            inner, text="Ollama AI engine is installed and ready. You can now use AI Chat!",
            font=get_system_font(13), text_color=Colors.TEXT_MUTED,
            justify="center", wraplength=500
        ).pack(pady=(0, 20))
        ctk.CTkButton(
            inner, text="Open AI Chat →", height=42, width=160,
            corner_radius=10, font=get_system_font(14, "bold"),
            fg_color=Colors.SUCCESS, hover_color=Colors.SUCCESS_HOVER,
            command=self.show_chat
        ).pack()

    def show_help(self):
        self.reset_page("Help & About")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        # --- About section ---
        about_card = self._card(content)
        about_card.pack(fill="x", pady=(0, 16))

        inner = ctk.CTkFrame(about_card, fg_color="transparent")
        inner.pack(padx=30, pady=28)

        # Brand row
        brand = ctk.CTkFrame(inner, fg_color="transparent")
        brand.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(
            brand, text="◆  AVEX",
            font=get_system_font(26, "bold"),
            text_color=Colors.ACCENT
        ).pack(side="left")
        ctk.CTkLabel(
            brand, text="v1.0.0",
            font=get_system_font(12),
            text_color=Colors.TEXT_MUTED
        ).pack(side="left", padx=(10, 0), pady=(6, 0))

        ctk.CTkLabel(
            inner, text="Private Developer Assistant — Offline-first, privacy-focused.",
            font=get_system_font(13), text_color=Colors.TEXT_SECONDARY, anchor="w"
        ).pack(fill="x", pady=(0, 14))

        # Feature chips row
        chips_row = ctk.CTkFrame(inner, fg_color="transparent")
        chips_row.pack(fill="x", pady=(0, 6))

        chips = ["Offline AI", "GitHub Integration", "Privacy-Focused", "Cross-Platform"]
        for chip_text in chips:
            chip = ctk.CTkFrame(chips_row, fg_color=Colors.ACCENT_SUBTLE, corner_radius=6)
            chip.pack(side="left", padx=(0, 8))
            ctk.CTkLabel(
                chip, text=chip_text,
                font=get_system_font(11), text_color=Colors.ACCENT_LIGHT
            ).pack(padx=10, pady=4)

        ctk.CTkLabel(
            inner, text="© 2026 Arunprakash",
            font=get_system_font(11), text_color=Colors.TEXT_MUTED, anchor="w"
        ).pack(fill="x", pady=(10, 0))

        # --- Setup guide ---
        self._page_header(content, "Setup Guide", "How to configure Avex and start using AI Chat.")

        guide_card = self._card(content)
        guide_card.pack(fill="x", pady=(0, 16))

        help_text = ctk.CTkTextbox(
            guide_card, height=440, corner_radius=0,
            font=get_system_font(12), wrap="word",
            fg_color=Colors.BG_SECONDARY,
            text_color=Colors.TEXT_SECONDARY,
            border_width=0
        )
        help_text.pack(fill="x", padx=2, pady=2)
        help_text.insert("1.0", show_setup_help())
        help_text.configure(state="disabled")

    # ================= WORKFLOWS =================
    def add_account_flow(self):
        """Show in-app form to add GitHub account"""
        self.reset_page("Add GitHub Account")
        
        fields = [
            ("username", "GitHub Username", False),
            ("token", "Personal Access Token", True)
        ]
        
        InputFormPage(
            self.page,
            "Add GitHub Account",
            fields,
            on_submit=self.on_account_submitted
        )

    def on_account_submitted(self, values):
        username = values.get("username", "").strip()
        token = values.get("token", "").strip()
        
        if not username or not token:
            self.show_notification("❌ Please fill all fields", "error")
            return

        # Validate the token against GitHub API before saving
        def task():
            return validate_token(token)

        def on_success(result):
            ok, msg = result
            if ok:
                # msg is the actual GitHub login — use it as the stored username
                add_account(msg, token)
                self.show_notification(f"✅ GitHub account '{msg}' saved", "success")
                self.show_accounts()
            else:
                self.show_notification(f"❌ {msg}", "error")

        def on_error(error):
            self.show_notification(f"❌ Token validation failed: {error}", "error")

        self._run_async(task, "Validating Token", on_success, on_error,
                        "Checking token with GitHub...")

    def delete_account_flow(self, acc_id):
        """Delete account and refresh"""
        if delete_account_by_id(acc_id):
            self.show_notification("🗑️ Account deleted", "success")
            self.show_accounts()

    def fetch_repos_flow(self):
        """Start fetch repos workflow with account selection"""
        accounts = get_accounts()
        if not accounts:
            self.show_notification("❌ No GitHub accounts saved", "error")
            return

        self.reset_page("Select Account")
        
        items = [(idx, username) for idx, username in accounts]
        SelectListPage(
            self.page,
            "Select GitHub Account",
            items,
            on_select=self.on_account_selected_for_repos
        )

    def on_account_selected_for_repos(self, acc_id):
        """Validate token, then fetch and display repos for selected account"""
        def proceed(acc_id, token, username):
            def task():
                return get_repositories(username, token)

            def on_success(repos):
                if not repos:
                    self.show_repos_page()
                    ctk.CTkLabel(
                        self.repos_container,
                        text="📭 No repositories found.",
                        font=get_system_font(14),
                        text_color=Colors.TEXT_MUTED
                    ).pack(pady=20)
                    return

                self.show_repos_page()
                for repo_name, url in repos:
                    repo_data = {"name": repo_name}
                    RepoCard(
                        self.repos_container,
                        repo=repo_data,
                        on_click=lambda r, u=url: self.on_repo_clicked(r["name"], u)
                    )
                self.show_notification(f"✅ Fetched {len(repos)} repositories", "success")

            def on_error(error):
                self.show_notification(f"❌ {error}", "error")
                self.show_repos_page()

            self._run_async(task, "Fetching Repositories", on_success, on_error,
                            f"Loading repos for {username}...")

        self._validate_account_then(acc_id, proceed, self.show_repos_page)

    def on_repo_clicked(self, name, url):
        """Handle repo card click"""
        self.show_notification(f"📦 {name}", "info")

    def upload_project_flow(self):
        """Start upload project workflow"""
        accounts = get_accounts()
        if not accounts:
            self.show_notification("❌ No GitHub accounts saved", "error")
            return

        self.workflow_context = {"type": "upload_project"}
        self.reset_page("Select Account")
        
        items = [(idx, username) for idx, username in accounts]
        SelectListPage(
            self.page,
            "Select GitHub Account",
            items,
            on_select=self.on_account_selected_for_upload
        )

    def _validate_account_then(self, acc_id, callback, fallback_page):
        """Validate a stored account's token before proceeding.
        Calls callback(acc_id, token, username) on success.
        Shows error and navigates to fallback_page on failure."""
        data = get_token_by_id(acc_id)
        if not data:
            self.show_notification("❌ Account not found", "error")
            fallback_page()
            return

        token, stored_username = data

        def task():
            return validate_token(token)

        def on_success(result):
            ok, msg = result
            if ok:
                actual_username = msg  # validate_token returns login on success
                # Update stored username if it doesn't match GitHub login
                if actual_username != stored_username:
                    delete_account_by_id(acc_id)
                    add_account(actual_username, token)
                callback(acc_id, token, actual_username)
            else:
                self.show_notification(
                    f"❌ Token expired or invalid — delete this account and re-add it.\n{msg}",
                    "error"
                )
                fallback_page()

        def on_error(error):
            self.show_notification(f"❌ Cannot verify token: {error}", "error")
            fallback_page()

        self._run_async(task, "Verifying Account", on_success, on_error,
                        "Checking token with GitHub...")

    def on_account_selected_for_upload(self, acc_id):
        """Validate token, then show repo name input form"""
        def proceed(acc_id, token, username):
            self.workflow_context["account_id"] = acc_id
            self.workflow_context["token"] = token
            self.workflow_context["username"] = username

            self.reset_page("Enter Repository Name")

            InputFormPage(
                self.page,
                "Enter Repository Name",
                [("repo_name", "Repository Name", False)],
                on_submit=self.on_repo_name_for_upload
            )

        self._validate_account_then(acc_id, proceed, self.show_upload)

    def on_repo_name_for_upload(self, values):
        """Select project folder and upload"""
        from github_secure_uploader import sanitize_repo_name
        repo_name = values.get("repo_name", "").strip()
        if not repo_name:
            self.show_notification("❌ Repository name required", "error")
            return

        repo_name = sanitize_repo_name(repo_name)
        self.workflow_context["repo_name"] = repo_name

        project_path = filedialog.askdirectory(title="Select Project Folder")
        if not project_path:
            self.show_upload()
            return

        token = self.workflow_context["token"]

        def status_update(msg):
            """Update the loading overlay with Git install progress"""
            try:
                self.after(0, lambda: self._update_loading_submessage(msg))
                # When Git is being downloaded / installed, show it in the main
                # title and drive the progress bar with the real percentage.
                lower = msg.lower()
                is_git_activity = any(k in lower for k in (
                    "git not found", "downloading git", "installing git", "git —"
                ))
                if is_git_activity:
                    short = msg.split("...")[0] + "..."
                    self.after(0, lambda s=short: self._update_loading_message(s))
                # Parse "(19%)" style percentage and push to bar
                pct_match = re.search(r'\((\d+)%\)', msg)
                if pct_match:
                    pct = int(pct_match.group(1))
                    self.after(0, lambda p=pct: self._set_loading_progress(p))
            except Exception:
                pass

        def task():
            return upload_project_with_token(token, repo_name, project_path,
                                             status_callback=status_update,
                                             progress_callback=lambda p: self.after(0, lambda pct=p: self._set_loading_progress(pct)))

        def on_success(result):
            # upload_project_with_token returns an error string (not exception)
            # for certain failures — detect and route as error.
            if isinstance(result, str) and result.startswith("❌"):
                first_line = result.split("\n")[0]
                self.show_notification(first_line, "error")
            else:
                # Show success with repo link
                self.show_notification("✅ Project uploaded successfully!", "success")
                self._show_upload_success(result)

        def on_error(error):
            self.show_notification(f"❌ {error}", "error")
            self.show_upload()

        self._run_async(task, "Uploading Project", on_success, on_error,
                        f"Pushing {repo_name} to GitHub...")

    def _show_upload_success(self, result):
        """Show a professional success page after project upload"""
        self.reset_page("Upload Complete")

        content = ctk.CTkFrame(self.page, fg_color="transparent")
        content.pack(anchor="n", fill="x", padx=36, pady=(24, 8))

        card = self._card(content)
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(padx=30, pady=30)

        ctk.CTkLabel(inner, text="✅", font=get_system_font(36)).pack(pady=(0, 12))
        ctk.CTkLabel(
            inner, text="Upload Successful!",
            font=get_system_font(22, "bold"), text_color=Colors.SUCCESS
        ).pack(pady=(0, 8))

        # Parse result for repo link
        result_text = str(result) if result else ""
        ctk.CTkLabel(
            inner, text=result_text,
            font=get_system_font(13), text_color=Colors.TEXT_SECONDARY,
            justify="center", wraplength=500
        ).pack(pady=(0, 24))

        btn_row = ctk.CTkFrame(inner, fg_color="transparent")
        btn_row.pack()

        ctk.CTkButton(
            btn_row, text="Upload Another", height=42, width=160,
            corner_radius=10, font=get_system_font(14, "bold"),
            fg_color=Colors.ACCENT, hover_color=Colors.ACCENT_HOVER,
            command=self.show_upload
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            btn_row, text="Back to Home", height=42, width=140,
            corner_radius=10, font=get_system_font(13),
            fg_color=Colors.BG_TERTIARY, hover_color=Colors.BG_HOVER,
            command=self.show_home
        ).pack(side="left")

    def upload_file_flow(self):
        """Start upload file workflow"""
        accounts = get_accounts()
        if not accounts:
            self.show_notification("❌ No GitHub accounts saved", "error")
            return

        self.workflow_context = {"type": "upload_file"}
        self.reset_page("Select Account")
        
        items = [(idx, username) for idx, username in accounts]
        SelectListPage(
            self.page,
            "Select GitHub Account",
            items,
            on_select=self.on_account_selected_for_file
        )

    def on_account_selected_for_file(self, acc_id):
        """Validate token, then fetch repos for file upload"""
        def proceed(acc_id, token, username):
            self.workflow_context["token"] = token
            self.workflow_context["username"] = username

            def task():
                return get_repositories(username, token)

            def on_success(repos):
                if not repos:
                    self.show_notification("📭 No repositories found", "warning")
                    self.show_file_upload()
                    return
                self.reset_page("Select Repository")
                items = [(name, name) for name, url in repos]
                SelectListPage(self.page, "Select Repository", items,
                              on_select=self.on_repo_selected_for_file)

            def on_error(error):
                self.show_notification(f"❌ {error}", "error")
                self.show_file_upload()

            self._run_async(task, "Fetching Repositories", on_success, on_error,
                            f"Loading repos for {username}...")

        self._validate_account_then(acc_id, proceed, self.show_file_upload)

    def on_repo_selected_for_file(self, repo_name):
        """Select and upload file"""
        self.workflow_context["repo_name"] = repo_name

        file_path = filedialog.askopenfilename(title="Select File to Upload")
        if not file_path:
            self.show_file_upload()
            return

        token = self.workflow_context["token"]
        username = self.workflow_context["username"]

        def task():
            return upload_file_to_repo(token, username, repo_name, file_path)

        def on_success(result):
            self.show_notification("✅ File uploaded successfully", "success")
            self.show_file_upload()

        def on_error(error):
            self.show_notification(f"❌ {error}", "error")
            self.show_file_upload()

        self._run_async(task, "Uploading File", on_success, on_error,
                        f"Uploading to {repo_name}...")

    def create_folder_flow(self):
        """Start create folder workflow"""
        accounts = get_accounts()
        if not accounts:
            self.show_notification("❌ No GitHub accounts saved", "error")
            return

        self.workflow_context = {"type": "create_folder"}
        self.reset_page("Select Account")
        
        items = [(idx, username) for idx, username in accounts]
        SelectListPage(
            self.page,
            "Select GitHub Account",
            items,
            on_select=self.on_account_selected_for_create
        )

    def create_file_flow(self):
        """Start create file workflow"""
        accounts = get_accounts()
        if not accounts:
            self.show_notification("❌ No GitHub accounts saved", "error")
            return

        self.workflow_context = {"type": "create_file"}
        self.reset_page("Select Account")
        
        items = [(idx, username) for idx, username in accounts]
        SelectListPage(
            self.page,
            "Select GitHub Account",
            items,
            on_select=self.on_account_selected_for_create
        )

    def on_account_selected_for_create(self, acc_id):
        """Validate token, then fetch repos for create operations"""
        def proceed(acc_id, token, username):
            self.workflow_context["token"] = token
            self.workflow_context["username"] = username

            def task():
                return get_repositories(username, token)

            def on_success(repos):
                if not repos:
                    self.show_notification("📭 No repositories found", "warning")
                    self.show_create()
                    return
                self.reset_page("Select Repository")
                items = [(name, name) for name, url in repos]
                SelectListPage(self.page, "Select Repository", items,
                              on_select=self.on_repo_selected_for_create)

            def on_error(error):
                self.show_notification(f"❌ {error}", "error")
                self.show_create()

            self._run_async(task, "Fetching Repositories", on_success, on_error,
                            f"Loading repos for {username}...")

        self._validate_account_then(acc_id, proceed, self.show_create)

    def on_repo_selected_for_create(self, repo_name):
        """Show input form for folder/file creation"""
        self.workflow_context["repo_name"] = repo_name
        
        if self.workflow_context["type"] == "create_folder":
            self.reset_page("Create Folder")
            
            InputFormPage(
                self.page,
                "Create Folder",
                [("folder_name", "Folder Name", False)],
                on_submit=self.on_folder_details_submitted
            )
        else:  # create_file
            self.reset_page("Create File")
            
            InputFormPage(
                self.page,
                "Create File",
                [
                    ("file_name", "File Name (e.g., README.md)", False),
                    ("content", "File Content", False)
                ],
                on_submit=self.on_file_details_submitted
            )

    def on_folder_details_submitted(self, values):
        """Create folder in repository"""
        folder_name = values.get("folder_name", "").strip()
        if not folder_name:
            self.show_notification("❌ Folder name required", "error")
            return

        token = self.workflow_context["token"]
        username = self.workflow_context["username"]
        repo_name = self.workflow_context["repo_name"]

        def task():
            return create_folder(token, username, repo_name, folder_name)

        self._run_async(task, "Creating Folder",
                        lambda r: (self.show_notification(f"📁 {r}", "success"), self.show_create()),
                        lambda e: self.show_notification(f"❌ {e}", "error"),
                        f"Creating {folder_name} in {repo_name}...")

    def on_file_details_submitted(self, values):
        """Create file in repository"""
        file_name = values.get("file_name", "").strip()
        content = values.get("content", "")

        if not file_name:
            self.show_notification("❌ File name required", "error")
            return

        token = self.workflow_context["token"]
        username = self.workflow_context["username"]
        repo_name = self.workflow_context["repo_name"]

        def task():
            return create_file(token, username, repo_name, file_name, content)

        self._run_async(task, "Creating File",
                        lambda r: (self.show_notification(f"📄 {r}", "success"), self.show_create()),
                        lambda e: self.show_notification(f"❌ {e}", "error"),
                        f"Creating {file_name} in {repo_name}...")

    # ================= CHAT HELPERS =================
    def _scroll_chat_to_bottom(self):
        """Scroll chat to bottom after a brief delay for layout"""
        try:
            if hasattr(self, 'chat_scroll'):
                self.chat_scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def write_user(self, text):
        """Add a right-aligned user message bubble"""
        if not hasattr(self, 'chat_scroll') or not getattr(self, '_chat_ready', False):
            return
        row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(6, 2))

        bubble = ctk.CTkFrame(row, fg_color=Colors.CHAT_USER_BG, corner_radius=14)
        bubble.pack(side="right", padx=(60, 0))

        ctk.CTkLabel(
            bubble, text=text,
            font=get_system_font(13), text_color="#FFFFFF",
            wraplength=420, justify="left", anchor="w"
        ).pack(padx=14, pady=10)

        self.after(50, self._scroll_chat_to_bottom)

    def write_assistant(self, text):
        """Add a left-aligned assistant message bubble"""
        if not hasattr(self, 'chat_scroll') or not getattr(self, '_chat_ready', False):
            return
        row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(2, 6))

        # Icon + bubble
        icon = ctk.CTkLabel(
            row, text="◆", font=get_system_font(14, "bold"),
            text_color=Colors.ACCENT, width=20
        )
        icon.pack(side="left", anchor="n", padx=(0, 6), pady=(4, 0))

        bubble = ctk.CTkFrame(row, fg_color=Colors.CHAT_ASSISTANT_BG, corner_radius=14,
                              border_width=1, border_color=Colors.BORDER)
        bubble.pack(side="left", padx=(0, 60))

        ctk.CTkLabel(
            bubble, text=text,
            font=get_system_font(13), text_color=Colors.TEXT_PRIMARY,
            wraplength=460, justify="left", anchor="w"
        ).pack(padx=14, pady=10)

        self.after(50, self._scroll_chat_to_bottom)

    def _show_typing_indicator(self):
        """Show animated typing indicator bubble"""
        if not hasattr(self, 'chat_scroll'):
            return
        self._typing_row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        self._typing_row.pack(fill="x", padx=12, pady=(2, 6))

        icon = ctk.CTkLabel(
            self._typing_row, text="◆", font=get_system_font(14, "bold"),
            text_color=Colors.ACCENT, width=20
        )
        icon.pack(side="left", anchor="n", padx=(0, 6), pady=(4, 0))

        bubble = ctk.CTkFrame(self._typing_row, fg_color=Colors.CHAT_ASSISTANT_BG,
                              corner_radius=14, border_width=1, border_color=Colors.BORDER)
        bubble.pack(side="left")

        self._typing_label = ctk.CTkLabel(
            bubble, text="Thinking ●○○",
            font=get_system_font(13), text_color=Colors.TEXT_MUTED
        )
        self._typing_label.pack(padx=14, pady=10)
        self._typing_anim_active = True
        self._typing_anim_idx = 0
        self._animate_typing_dots()
        self.after(50, self._scroll_chat_to_bottom)

    def _animate_typing_dots(self):
        if not self._typing_anim_active:
            return
        frames = ["Thinking ●○○", "Thinking ○●○", "Thinking ○○●"]
        self._typing_anim_idx = (self._typing_anim_idx + 1) % len(frames)
        try:
            self._typing_label.configure(text=frames[self._typing_anim_idx])
            self.after(400, self._animate_typing_dots)
        except Exception:
            pass

    def _hide_typing_indicator(self):
        """Remove typing indicator bubble"""
        self._typing_anim_active = False
        if hasattr(self, '_typing_row') and self._typing_row:
            try:
                self._typing_row.destroy()
            except Exception:
                pass
            self._typing_row = None

    def _set_chat_input_enabled(self, enabled):
        """Enable or disable chat input controls"""
        state = "normal" if enabled else "disabled"
        if hasattr(self, 'chat_input'):
            self.chat_input.configure(state=state)
        if hasattr(self, 'chat_send_btn'):
            self.chat_send_btn.configure(state=state)

    def process_chat_input(self, event=None):
        user_input = self.chat_input.get().strip()
        if not user_input:
            return

        self.chat_input.delete(0, "end")
        self.write_user(user_input)

        intent = detect_intent(user_input)

        # Handle quick local operations immediately
        try:
            if intent == "HELP_SETUP":
                self.write_assistant("📘 Opening Help & Guide...")
                self.show_help()
                return
            elif intent == "ADD_GITHUB_ACCOUNT":
                self.write_assistant("🔐 Opening Add Account...")
                self.add_account_flow()
                return
            elif intent == "DELETE_GITHUB_ACCOUNT":
                self.write_assistant("🔐 Opening GitHub Accounts...")
                self.show_accounts()
                return
            elif intent == "UPLOAD_GITHUB":
                self.write_assistant("🚀 Opening Upload Project...")
                self.upload_project_flow()
                return
            elif intent == "SHOW_REPOS":
                self.write_assistant("📦 Opening GitHub Repos...")
                self.fetch_repos_flow()
                return
            elif intent == "UPLOAD_FILE_REPO":
                self.write_assistant("📄 Opening File Upload...")
                self.upload_file_flow()
                return
            elif intent == "CREATE_REPO_ITEM":
                self.write_assistant("📁 Opening Create File/Folder...")
                self.show_create()
                return
            elif intent == "SAVE_MEMORY":
                save_memory(user_input.replace("remember", "").strip())
                self.write_assistant("🧠 Saved.")
                return
            elif intent == "RECALL_MEMORY":
                self.write_assistant(recall_last_memory() or "🤔 Nothing saved.")
                return
            elif intent == "REMINDER":
                self.write_assistant(add_reminder(user_input))
                return
            elif intent == "PROJECT":
                self.write_assistant(get_last_project())
                return
            elif intent == "LOCATION":
                self.write_assistant(find_coffee_shops())
                return
        except Exception as e:
            self.write_assistant(f"❌ Error: {e}")
            return

        # AI Chat — show typing indicator and run async
        self._show_typing_indicator()
        self._set_chat_input_enabled(False)
        try:
            self.status.configure(text="💬 AI is thinking...")
        except Exception:
            pass

        def ai_task():
            return ask_ai(user_input)

        def on_response(response):
            try:
                self._hide_typing_indicator()
                self.write_assistant(response)
                self._set_chat_input_enabled(True)
                self.status.configure(text="Ready")
            except Exception:
                pass

        def on_error(error):
            try:
                self._hide_typing_indicator()
                self.write_assistant(f"❌ Error: {error}")
                self._set_chat_input_enabled(True)
                self.status.configure(text="Ready")
            except Exception:
                pass

        def worker():
            try:
                result = ai_task()
                self.after(0, lambda: on_response(result))
            except Exception as e:
                # Capture error text NOW — Python 3 deletes 'e' after the
                # except block, so the lambda must not reference 'e' directly.
                _err = str(e)
                self.after(0, lambda: on_error(_err))
        threading.Thread(target=worker, daemon=True).start()


# ================= RUN =================
if __name__ == "__main__":
    import time
    
    # Launch main application
    app = AvexApp()

    # Show splash screen on top of the main window
    splash = Splash(app)
    splash.update_status("Initializing...", 0.3)
    app.update()
    time.sleep(0.4)
    splash.update_status("Loading modules...", 0.6)
    app.update()
    time.sleep(0.3)
    splash.update_status("Starting Avex...", 0.9)
    app.update()
    time.sleep(0.3)
    splash.destroy()

    app.mainloop()
