import customtkinter as ctk
from ui_utils import get_system_font, Colors


class RepoCard(ctk.CTkFrame):
    """Professional repository card with hover effects"""
    def __init__(self, parent, repo, on_click):
        super().__init__(
            parent,
            corner_radius=12,
            fg_color=Colors.BG_SECONDARY,
            border_width=1,
            border_color=Colors.BORDER
        )
        self.pack(fill="x", pady=3)
        self._on_click = on_click
        self._repo = repo

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="x", padx=18, pady=14)

        # Left: colored icon circle + name
        icon_frame = ctk.CTkFrame(inner, width=36, height=36, corner_radius=18, fg_color=Colors.ACCENT_SUBTLE)
        icon_frame.pack(side="left", padx=(0, 12))
        icon_frame.pack_propagate(False)
        ctk.CTkLabel(icon_frame, text="📦", font=get_system_font(14)).pack(expand=True)

        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        self.name_label = ctk.CTkLabel(
            left,
            text=repo['name'],
            font=get_system_font(14, "bold"),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        )
        self.name_label.pack(fill="x")

        ctk.CTkLabel(
            left,
            text="GitHub Repository",
            font=get_system_font(11),
            text_color=Colors.TEXT_MUTED,
            anchor="w"
        ).pack(fill="x")

        # Right: arrow button
        self.arrow = ctk.CTkButton(
            inner, text="→", width=36, height=36,
            corner_radius=18, font=get_system_font(16, "bold"),
            fg_color=Colors.BG_TERTIARY, hover_color=Colors.ACCENT,
            text_color=Colors.TEXT_MUTED,
            command=lambda: self._on_click(self._repo)
        )
        self.arrow.pack(side="right", padx=(10, 0))

        # Clickable
        for w in [self, inner, left, self.name_label, icon_frame]:
            w.bind("<Button-1>", lambda e: self._on_click(self._repo))
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    def _on_enter(self, event):
        self.configure(fg_color=Colors.BG_TERTIARY, border_color=Colors.ACCENT)

    def _on_leave(self, event):
        self.configure(fg_color=Colors.BG_SECONDARY, border_color=Colors.BORDER)
