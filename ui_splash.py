import customtkinter as ctk
from ui_utils import get_system_font, Colors

class Splash(ctk.CTkToplevel):
    """Professional splash screen for Avex startup"""
    
    def __init__(self, root):
        super().__init__(root)
        
        self.geometry("540x340")
        self.overrideredirect(True)
        
        # Center on screen
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (540 // 2)
        y = (self.winfo_screenheight() // 2) - (340 // 2)
        self.geometry(f"540x340+{x}+{y}")
        
        # Main container
        container = ctk.CTkFrame(
            self,
            fg_color=Colors.BG_PRIMARY,
            border_width=2,
            border_color=Colors.ACCENT,
            corner_radius=20
        )
        container.pack(fill="both", expand=True, padx=1, pady=1)
        
        # Spacer
        ctk.CTkFrame(container, fg_color="transparent", height=55).pack()
        
        # App logo
        ctk.CTkLabel(
            container,
            text="◆  AVEX",
            font=get_system_font(42, "bold"),
            text_color=Colors.ACCENT
        ).pack(pady=(0, 6))
        
        # Tagline
        ctk.CTkLabel(
            container,
            text="Private Developer Assistant",
            font=get_system_font(14),
            text_color=Colors.TEXT_SECONDARY
        ).pack(pady=(0, 8))

        # Platform badge
        import platform
        os_name = platform.system()
        os_label = {"Windows": "Windows", "Linux": "Linux", "Darwin": "macOS"}.get(os_name, os_name)
        badge = ctk.CTkFrame(container, fg_color=Colors.ACCENT_SUBTLE, corner_radius=8)
        badge.pack(pady=(0, 40))
        ctk.CTkLabel(
            badge, text=f"Running on {os_label}",
            font=get_system_font(10), text_color=Colors.ACCENT_LIGHT
        ).pack(padx=12, pady=4)
        
        # Status label
        self.status = ctk.CTkLabel(
            container,
            text="Starting...",
            font=get_system_font(12),
            text_color=Colors.TEXT_MUTED
        )
        self.status.pack(pady=(0, 12))
        
        # Progress bar
        self.progress = ctk.CTkProgressBar(
            container,
            width=340,
            height=4,
            progress_color=Colors.ACCENT,
            fg_color=Colors.BG_SECONDARY,
            corner_radius=2
        )
        self.progress.pack(pady=(0, 15))
        self.progress.set(0.1)
        
        # Version
        ctk.CTkLabel(
            container,
            text="v1.0.0",
            font=get_system_font(10),
            text_color=Colors.TEXT_DISABLED
        ).pack(side="bottom", pady=16)
        
        self.update()
    
    def update_status(self, text, progress=None):
        self.status.configure(text=text)
        if progress is not None:
            self.progress.set(progress)
        self.update_idletasks()
        self.update()
    
    def close(self):
        self.destroy()
