import subprocess
import sys

MODEL_NAME = "phi3"


def _get_startupinfo():
    """Hide console windows on Windows"""
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        return si
    return None


def _get_platform_subprocess_kwargs():
    """Return platform-specific kwargs for subprocess calls."""
    if sys.platform == "win32":
        return {
            "startupinfo": _get_startupinfo(),
            "creationflags": subprocess.CREATE_NO_WINDOW,
        }
    return {}


def ask_ai(prompt: str) -> str:
    """
    Sends prompt to Ollama and returns response
    """
    try:
        result = subprocess.run(
            ["ollama", "run", MODEL_NAME, prompt],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            **_get_platform_subprocess_kwargs(),
        )

        if result.returncode != 0:
            return "❌ AI engine error."

        response = result.stdout.strip()
        return response if response else "⚠️ No response from AI."

    except FileNotFoundError:
        return "❌ Ollama is not installed. Go to AI Chat and click 'Setup AI Engine' to install it."
    except PermissionError:
        return (
            "❌ Ollama is installed but has wrong permissions.\n"
            "Go to AI Chat → click 'Reinstall' or run in terminal:\n"
            "sudo chmod 755 /usr/local/bin/ollama"
        )
    except Exception as e:
        return f"❌ AI failed: {e}"
