import os
import sys

def get_app_data_dir(app_name="Avex"):
    if sys.platform.startswith("win"):
        base = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
        path = os.path.join(base, app_name)
    else:
        path = os.path.expanduser(f"~/.{app_name.lower()}")

    os.makedirs(path, exist_ok=True)
    return path
