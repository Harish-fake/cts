import customtkinter as ctk

class PageAnimator:
    def __init__(self, container):
        self.container = container
        self.current_page = None

    def slide_to(self, new_page, direction="left", on_complete=None):
        width = self.container.winfo_width()
        if width <= 1:
            width = 1200  # Default width

        start_x = width if direction == "left" else -width
        end_x = 0

        new_page.place(x=start_x, y=0, relheight=1, relwidth=1)

        def animate(x):
            try:
                if (direction == "left" and x <= end_x) or \
                   (direction == "right" and x >= end_x):
                    new_page.place_forget()
                    new_page.grid(row=0, column=0, sticky="nsew")
                    self.current_page = new_page
                    if on_complete:
                        self.container.after(50, on_complete)
                    return

                step = -40 if direction == "left" else 40
                new_page.place(x=x + step, y=0, relheight=1, relwidth=1)
                self.container.after(10, lambda: animate(x + step))
            except Exception:
                # If animation fails, just grid the page
                try:
                    new_page.place_forget()
                    new_page.grid(row=0, column=0, sticky="nsew")
                except Exception:
                    pass
                if on_complete:
                    on_complete()

        animate(start_x)
