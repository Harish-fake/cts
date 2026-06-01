import customtkinter as ctk

class ScrollPage(ctk.CTkScrollableFrame):
    def __init__(self, parent):
        super().__init__(
            parent,
            fg_color="transparent"
        )

        # attach using grid ONLY
        self.grid(row=0, column=0, sticky="nsew")

        # ✅ CORRECT PLACE to stop vertical stretching
        self._parent_frame.grid_propagate(False)

    def clear(self):
        for widget in self.winfo_children():
            widget.destroy()
