import customtkinter as ctk
from ui_utils import get_system_font, Colors


class SelectListPage(ctk.CTkFrame):
    """Professional account/item selector with card-style items"""
    def __init__(self, parent, title, items, on_select):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.pack(fill="both", expand=True, padx=36, pady=16)
        self.on_select = on_select

        # Header
        ctk.CTkLabel(
            self,
            text=title,
            font=get_system_font(22, "bold"),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            self,
            text="Select an option to continue",
            font=get_system_font(12),
            text_color=Colors.TEXT_MUTED,
            anchor="w"
        ).pack(fill="x", pady=(0, 20))

        # List container
        list_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            scrollbar_button_color=Colors.BG_TERTIARY,
            scrollbar_button_hover_color=Colors.BG_HOVER
        )
        list_frame.pack(fill="both", expand=True)

        for item_id, label in items:
            item_card = ctk.CTkFrame(
                list_frame,
                fg_color=Colors.BG_SECONDARY,
                corner_radius=12,
                border_width=1,
                border_color=Colors.BORDER
            )
            item_card.pack(fill="x", pady=3)

            inner = ctk.CTkFrame(item_card, fg_color="transparent")
            inner.pack(fill="x", padx=18, pady=14)

            # Avatar circle
            avatar = ctk.CTkFrame(
                inner, width=36, height=36,
                corner_radius=18, fg_color=Colors.ACCENT_SUBTLE
            )
            avatar.pack(side="left", padx=(0, 12))
            avatar.pack_propagate(False)
            first_char = str(label)[0].upper() if label else "?"
            ctk.CTkLabel(
                avatar, text=first_char,
                font=get_system_font(14, "bold"),
                text_color=Colors.ACCENT_LIGHT
            ).pack(expand=True)

            ctk.CTkLabel(
                inner,
                text=label,
                font=get_system_font(14),
                text_color=Colors.TEXT_PRIMARY,
                anchor="w"
            ).pack(side="left", fill="x", expand=True)

            ctk.CTkButton(
                inner,
                text="Select  →",
                width=100,
                height=34,
                corner_radius=8,
                font=get_system_font(12, "bold"),
                fg_color=Colors.ACCENT,
                hover_color=Colors.ACCENT_HOVER,
                command=lambda i=item_id: self.select(i)
            ).pack(side="right")

    def select(self, item_id):
        self.on_select(item_id)


class InputFormPage(ctk.CTkFrame):
    """Professional form with labeled fields and styled inputs"""
    def __init__(self, parent, title, fields, on_submit):
        super().__init__(parent, fg_color="transparent", corner_radius=0)
        self.pack(fill="both", expand=True, padx=36, pady=16)
        self.on_submit = on_submit
        self.entries = {}

        # Header
        ctk.CTkLabel(
            self,
            text=title,
            font=get_system_font(22, "bold"),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 20))

        # Form card
        form_card = ctk.CTkFrame(
            self,
            fg_color=Colors.BG_SECONDARY,
            corner_radius=14,
            border_width=1,
            border_color=Colors.BORDER
        )
        form_card.pack(fill="x")

        for field_name, field_label, is_password in fields:
            ctk.CTkLabel(
                form_card,
                text=field_label.upper(),
                font=get_system_font(11, "bold"),
                text_color=Colors.TEXT_MUTED,
                anchor="w"
            ).pack(fill="x", padx=22, pady=(18, 4))

            entry = ctk.CTkEntry(
                form_card,
                height=44,
                corner_radius=10,
                font=get_system_font(13),
                fg_color=Colors.INPUT_BG,
                border_color=Colors.INPUT_BORDER,
                border_width=1,
                text_color=Colors.TEXT_PRIMARY,
                placeholder_text=f"Enter {field_label.lower()}...",
                placeholder_text_color=Colors.TEXT_DISABLED,
                show="•" if is_password else ""
            )
            entry.pack(fill="x", padx=22, pady=(0, 4))
            self.entries[field_name] = entry

        # Button row
        btn_frame = ctk.CTkFrame(form_card, fg_color="transparent")
        btn_frame.pack(fill="x", padx=22, pady=22)

        ctk.CTkButton(
            btn_frame,
            text="Submit  →",
            height=44,
            width=160,
            corner_radius=10,
            font=get_system_font(14, "bold"),
            fg_color=Colors.ACCENT,
            hover_color=Colors.ACCENT_HOVER,
            command=self.submit
        ).pack(side="left")

    def submit(self):
        values = {name: entry.get() for name, entry in self.entries.items()}
        self.on_submit(values)


class NotificationBanner(ctk.CTkFrame):
    """Sleek notification toast with icon and auto-dismiss"""
    def __init__(self, parent, message, msg_type="info"):
        super().__init__(parent, corner_radius=12, height=46)

        # icon_bg: a subtle background for the icon circle
        colors = {
            "success": (Colors.NOTIF_SUCCESS, Colors.SUCCESS, "✓", Colors.SUCCESS_SUBTLE),
            "error":   (Colors.NOTIF_ERROR, Colors.ERROR, "✕", Colors.ERROR_SUBTLE),
            "info":    (Colors.NOTIF_INFO, Colors.ACCENT, "ℹ", Colors.ACCENT_SUBTLE),
            "warning": (Colors.NOTIF_WARNING, Colors.WARNING, "⚠", Colors.ACCENT_DIM),
        }

        bg, border, icon, icon_bg = colors.get(msg_type, colors["info"])

        self.configure(fg_color=bg, border_width=1, border_color=border)

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=10)

        # Icon badge
        icon_badge = ctk.CTkFrame(inner, width=24, height=24, corner_radius=12, fg_color=icon_bg)
        icon_badge.pack(side="left", padx=(0, 10))
        icon_badge.pack_propagate(False)
        ctk.CTkLabel(icon_badge, text=icon, font=get_system_font(11, "bold"), text_color=border).pack(expand=True)

        ctk.CTkLabel(
            inner,
            text=message,
            font=get_system_font(13),
            text_color=Colors.TEXT_PRIMARY,
            anchor="w"
        ).pack(side="left", fill="x", expand=True)

        # Dismiss button
        ctk.CTkButton(
            inner, text="×", width=24, height=24, corner_radius=12,
            fg_color="transparent", hover_color=Colors.BG_HOVER,
            text_color=Colors.TEXT_MUTED, font=get_system_font(14),
            command=self.destroy
        ).pack(side="right")

        # Auto-hide
        self.after(5000, self._safe_destroy)

    def _safe_destroy(self):
        try:
            self.destroy()
        except Exception:
            pass
