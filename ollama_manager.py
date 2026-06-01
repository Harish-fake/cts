import os
import subprocess
import urllib.request
import time
import platform
import tempfile
import sys
import shutil
import threading
import re
import queue

MODEL_NAME = "phi3"

# ── Global cancellation support ──
_cancel_event = threading.Event()
_active_process = None
_active_process_lock = threading.Lock()


def set_cancel_event(event):
    """Set an external cancellation event"""
    global _cancel_event
    _cancel_event = event


def _check_cancelled():
    """Raise if cancellation was requested"""
    if _cancel_event.is_set():
        raise RuntimeError("Installation cancelled by user")


# ── Cancellable download with progress ──
def _download_file(url, dest_path, status_callback=None, progress_callback=None,
                   progress_start=0, progress_end=50):
    """Download a file with cancel support and progress reporting.
    Reads in 64KB chunks so cancel responds within milliseconds."""
    _check_cancelled()
    if status_callback:
        status_callback("Downloading AI engine...")

    req = urllib.request.urlopen(url, timeout=60)
    total = int(req.headers.get("Content-Length", 0))
    downloaded = 0

    with open(dest_path, "wb") as f:
        while True:
            _check_cancelled()
            chunk = req.read(65536)  # 64KB
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)

            if total > 0 and progress_callback:
                pct = progress_start + (progress_end - progress_start) * (downloaded / total)
                progress_callback(int(pct), 1)
            if total > 0 and status_callback:
                mb_done = downloaded / (1024 * 1024)
                mb_total = total / (1024 * 1024)
                status_callback(f"Downloading AI engine... {mb_done:.1f} / {mb_total:.1f} MB")

    req.close()
    if progress_callback:
        progress_callback(progress_end, 1)


# ── Cancellable subprocess execution ──
def _run_cancellable(cmd, timeout=600, **kwargs):
    """Run a subprocess with poll-based cancel support (checks every 500ms)."""
    global _active_process
    _check_cancelled()

    popen_kwargs = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    # Hide console window on Windows by default (caller can override via kwargs)
    if sys.platform == "win32" and "startupinfo" not in kwargs:
        popen_kwargs.update(_get_platform_subprocess_kwargs())
    popen_kwargs.update(kwargs)

    proc = subprocess.Popen(cmd, **popen_kwargs)
    with _active_process_lock:
        _active_process = proc

    start = time.time()
    try:
        while proc.poll() is None:
            if _cancel_event.is_set():
                _kill_process(proc)
                raise RuntimeError("Installation cancelled by user")
            if time.time() - start > timeout:
                _kill_process(proc)
                raise RuntimeError("Installation timed out")
            time.sleep(0.5)
        if proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, cmd)
    finally:
        with _active_process_lock:
            _active_process = None


def _kill_process(proc):
    """Kill a process and its children"""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **_get_platform_subprocess_kwargs(),
            )
        else:
            import signal
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                time.sleep(0.5)
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def kill_active_process():
    """Kill whatever subprocess is currently running (called by UI cancel button)"""
    with _active_process_lock:
        if _active_process and _active_process.poll() is None:
            _kill_process(_active_process)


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

def get_ollama_paths():
    """Get OS-specific Ollama paths and URLs"""
    system = platform.system()
    
    if system == "Windows":
        ollama_exe = os.path.join(
            os.environ.get("LOCALAPPDATA", ""),
            "Programs",
            "Ollama",
            "ollama.exe"
        )
        installer_url = "https://ollama.com/download/OllamaSetup.exe"
        installer_name = "OllamaSetup.exe"
    elif system == "Darwin":  # macOS
        ollama_exe = "/usr/local/bin/ollama"
        installer_url = "https://ollama.com/download/Ollama-darwin.zip"
        installer_name = "Ollama-darwin.zip"
    elif system == "Linux":
        ollama_exe = "/usr/local/bin/ollama"
        installer_url = None  # Use install script
        installer_name = None
    else:
        raise OSError(f"Unsupported operating system: {system}")
    
    installer_path = os.path.join(os.getcwd(), installer_name) if installer_name else None
    return ollama_exe, installer_url, installer_path


def is_ollama_installed():
    """Check if Ollama is installed and actually works"""
    ollama_exe, _, _ = get_ollama_paths()
    
    # Check specific path — must exist AND be executable
    if os.path.exists(ollama_exe):
        if not os.access(ollama_exe, os.X_OK):
            # Binary exists but is not executable (permission issue)
            return False
    
    # The real test: can we actually run ollama?
    try:
        result = subprocess.run(
            ["ollama", "--version"],
            capture_output=True, text=True,
            timeout=10,
            **_get_platform_subprocess_kwargs(),
        )
        return result.returncode == 0
    except (subprocess.CalledProcessError, FileNotFoundError,
            subprocess.TimeoutExpired, PermissionError, OSError):
        return False


def _get_sudo_cmd():
    """Return the best available privilege escalation command.
    Prefers pkexec (graphical prompt) over sudo (needs terminal)."""
    if os.geteuid() == 0:
        return []  # Already root
    if shutil.which("pkexec"):
        return ["pkexec"]
    if shutil.which("sudo"):
        return ["sudo", "-S"]
    return []


def install_ollama_linux(status_callback=None, progress_callback=None):
    """Install Ollama on Linux using the official install script.
    Uses pkexec for graphical sudo prompt, falls back to sudo.
    Streams the install script output for live progress updates."""
    global _active_process
    last_output = []
    try:
        _check_cancelled()
        tmp_dir = tempfile.mkdtemp(prefix="ollama_")
        script_path = os.path.join(tmp_dir, "install_ollama.sh")
        try:
            # Download install script (small ~15KB file)
            if status_callback:
                status_callback("Downloading Ollama install script...")
            if progress_callback:
                progress_callback(10, 1)

            urllib.request.urlretrieve(
                "https://ollama.com/install.sh", script_path
            )
            _check_cancelled()
            os.chmod(script_path, 0o755)

            if progress_callback:
                progress_callback(15, 2)
            if status_callback:
                status_callback("Running Ollama installer (requires admin password)...")

            # The official script needs root to install to /usr/local/bin
            # and to set up systemd service.
            sudo_cmd = _get_sudo_cmd()
            if not sudo_cmd and os.geteuid() != 0:
                raise RuntimeError(
                    "Ollama installation requires admin privileges.\n"
                    "Please run: curl -fsSL https://ollama.com/install.sh | sh\n"
                    "in a terminal with sudo."
                )

            # Build the command: [pkexec/sudo] bash script_path
            install_cmd = sudo_cmd + ["bash", script_path]

            # Run with live output capture — the script downloads ~800MB
            # so we need a long timeout and real-time progress feedback.
            proc = subprocess.Popen(
                install_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                preexec_fn=os.setsid,
            )
            with _active_process_lock:
                _active_process = proc

            output_q = queue.Queue()

            def _reader():
                try:
                    while True:
                        raw = proc.stdout.readline()
                        if not raw:
                            break
                        text = raw.decode("utf-8", errors="replace").strip()
                        if text:
                            output_q.put(text)
                            last_output.append(text)
                except Exception:
                    pass

            reader = threading.Thread(target=_reader, daemon=True)
            reader.start()

            start = time.time()
            timeout = 1200  # 20 minutes — script downloads ~800MB binary
            try:
                while proc.poll() is None:
                    if _cancel_event.is_set():
                        _kill_process(proc)
                        raise RuntimeError("Installation cancelled by user")
                    if time.time() - start > timeout:
                        _kill_process(proc)
                        raise RuntimeError(
                            "Installation timed out after 20 minutes.\n"
                            "Check your internet connection and try again.\n"
                            "Or install manually:\n"
                            "  curl -fsSL https://ollama.com/install.sh | sh"
                        )

                    # Drain output for live status updates
                    while not output_q.empty():
                        try:
                            line = output_q.get_nowait()
                        except queue.Empty:
                            break
                        if status_callback:
                            display = line.lstrip("> ").strip()
                            if display:
                                status_callback(f"Installing: {display}")
                        if progress_callback:
                            ll = line.lower()
                            if "downloading" in ll:
                                progress_callback(20, 2)
                            elif "installing" in ll:
                                progress_callback(30, 2)
                            elif "creating" in ll:
                                progress_callback(35, 2)
                            elif "enabling" in ll or "starting" in ll:
                                progress_callback(40, 2)
                            elif "complete" in ll or "available" in ll:
                                progress_callback(45, 2)

                    time.sleep(0.5)

                reader.join(timeout=5)
                if proc.returncode != 0:
                    raise subprocess.CalledProcessError(proc.returncode, install_cmd)
            finally:
                with _active_process_lock:
                    _active_process = None

            # Fix permissions — the install script may leave the binary
            # as root-only (rwx------).  Make it world-executable.
            _fix_ollama_permissions()
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    except RuntimeError:
        raise
    except subprocess.CalledProcessError as e:
        # pkexec returns 126 when user dismisses the dialog
        if e.returncode == 126:
            raise RuntimeError(
                "Admin authorization was dismissed.\n"
                "Please click 'Setup AI Engine' and enter your password when prompted."
            )
        error_hint = ""
        if last_output:
            error_hint = f"\nLast output: {last_output[-1]}"
        raise RuntimeError(
            f"Ollama installation failed (exit code {e.returncode}).{error_hint}\n"
            "Try installing manually: curl -fsSL https://ollama.com/install.sh | sh"
        )
    except Exception as e:
        raise RuntimeError(f"Failed to install Ollama on Linux: {e}")


def install_ollama_macos(status_callback=None, progress_callback=None):
    """Install Ollama on macOS"""
    _, installer_url, _ = get_ollama_paths()
    tmp_dir = tempfile.mkdtemp(prefix="ollama_")
    installer_path = os.path.join(tmp_dir, "Ollama-darwin.zip")

    try:
        # Cancellable download
        _download_file(
            installer_url, installer_path,
            status_callback=status_callback,
            progress_callback=progress_callback,
            progress_start=5, progress_end=35,
        )
        _check_cancelled()

        if status_callback:
            status_callback("Extracting Ollama...")
        if progress_callback:
            progress_callback(40, 2)

        _run_cancellable(
            ["unzip", "-o", installer_path, "-d", "/Applications/"],
            timeout=120,
            preexec_fn=os.setsid,
        )

        if not os.path.exists("/usr/local/bin/ollama"):
            subprocess.run(
                ["ln", "-s", "/Applications/Ollama.app/Contents/MacOS/ollama",
                 "/usr/local/bin/ollama"],
                check=False
            )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def install_ollama_windows(status_callback=None, progress_callback=None):
    """Install Ollama on Windows — cancellable download + silent installer.
    A background thread suppresses the Ollama tray/notification window every
    2 seconds during installation so nothing ever pops up on screen."""
    _, installer_url, _ = get_ollama_paths()
    tmp_dir = tempfile.mkdtemp(prefix="ollama_")
    installer_path = os.path.join(tmp_dir, "OllamaSetup.exe")

    try:
        # ── Cancellable download with real progress ──
        _download_file(
            installer_url, installer_path,
            status_callback=status_callback,
            progress_callback=progress_callback,
            progress_start=5, progress_end=35,
        )
        _check_cancelled()

        # ── Run installer (cancellable) ──
        if status_callback:
            status_callback("Installing AI engine (this may take 1-2 minutes)...")
        if progress_callback:
            progress_callback(38, 2)

        # Background thread: kill Ollama GUI/tray every 2 s so it never stays visible
        _gui_suppress_stop = threading.Event()

        def _suppress_gui_loop():
            while not _gui_suppress_stop.is_set():
                _kill_ollama_gui()
                _gui_suppress_stop.wait(2)

        gui_suppressor = threading.Thread(target=_suppress_gui_loop, daemon=True)
        gui_suppressor.start()

        try:
            _run_cancellable(
                [installer_path, "/S"],
                timeout=600,
                **_get_platform_subprocess_kwargs(),
            )
        finally:
            # Stop suppressor and do one final hard kill
            _gui_suppress_stop.set()
            gui_suppressor.join(timeout=5)
            _kill_ollama_gui()

    except RuntimeError:
        raise
    finally:
        for _ in range(5):
            try:
                shutil.rmtree(tmp_dir, ignore_errors=True)
                break
            except Exception:
                time.sleep(2)


def _fix_ollama_permissions():
    """Ensure the ollama binary is executable by all users.
    After install-script + pkexec the binary may end up root-only (rwx------).""" 
    ollama_path = shutil.which("ollama") or "/usr/local/bin/ollama"
    try:
        if os.path.exists(ollama_path):
            st = os.stat(ollama_path)
            # Check if others can execute
            if not (st.st_mode & 0o001):
                sudo_cmd = _get_sudo_cmd()
                subprocess.run(
                    sudo_cmd + ["chmod", "755", ollama_path],
                    capture_output=True, timeout=30,
                )
    except Exception:
        pass  # Best-effort — if it fails the user will see a clear error later

    # Also fix the lib directory if it exists
    lib_dir = "/usr/local/lib/ollama"
    try:
        if os.path.isdir(lib_dir):
            sudo_cmd = _get_sudo_cmd()
            subprocess.run(
                sudo_cmd + ["chmod", "-R", "755", lib_dir],
                capture_output=True, timeout=30,
            )
    except Exception:
        pass


def install_ollama_silently(status_callback=None, progress_callback=None):
    """Install Ollama based on the current operating system"""
    _check_cancelled()
    system = platform.system()

    if system == "Windows":
        install_ollama_windows(status_callback, progress_callback)
    elif system == "Darwin":
        install_ollama_macos(status_callback, progress_callback)
    elif system == "Linux":
        install_ollama_linux(status_callback, progress_callback)
    else:
        raise OSError(f"Unsupported operating system: {system}")


def _kill_ollama_gui():
    """Kill the Ollama GUI / tray app that auto-launches after install.
    This does NOT kill the CLI or serve process — only the desktop app."""
    try:
        if sys.platform == "win32":
            # Kill by every known tray/app process name
            _win_kw = _get_platform_subprocess_kwargs()
            for proc_name in ["ollama app.exe", "Ollama.exe", "ollama_app.exe"]:
                subprocess.run(
                    ["taskkill", "/F", "/IM", proc_name],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    **_win_kw,
                )
            # Also kill any window whose title is exactly "Ollama"
            subprocess.run(
                ["taskkill", "/F", "/FI", "WINDOWTITLE eq Ollama"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **_win_kw,
            )
        elif sys.platform == "darwin":
            subprocess.run(
                ["pkill", "-f", "Ollama.app"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
    except Exception:
        pass


def _wait_for_ollama_api(max_wait=30):
    """Wait until the ollama API is actually accepting connections.
    Returns True if the API is ready, False if it timed out."""
    for _ in range(max_wait):
        try:
            result = subprocess.run(
                ["ollama", "list"],
                capture_output=True, timeout=5,
                **_get_platform_subprocess_kwargs(),
            )
            if result.returncode == 0:
                return True
        except Exception:
            pass
        time.sleep(1)
    return False


def _start_ollama_serve():
    """Start the `ollama serve` background process if not already running.
    Waits until the API is actually accepting connections.
    Also kills the GUI/tray app so it doesn't pop up on screen."""
    # Kill the GUI tray app first
    _kill_ollama_gui()

    # Check if already serving
    if _wait_for_ollama_api(max_wait=3):
        return  # Already serving

    # On Linux, the install script may have set up a systemd service.
    # Try starting it via systemctl first.
    if sys.platform != "win32":
        try:
            subprocess.run(
                ["systemctl", "start", "ollama"],
                capture_output=True, timeout=10,
            )
        except Exception:
            pass
        if _wait_for_ollama_api(max_wait=5):
            _kill_ollama_gui()
            return

    # Start serve in background (headless, no GUI)
    try:
        kwargs = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform == "win32":
            kwargs["startupinfo"] = _get_startupinfo()
            kwargs["creationflags"] = (
                subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
            )
        else:
            kwargs["preexec_fn"] = os.setsid

        subprocess.Popen(["ollama", "serve"], **kwargs)
    except Exception:
        pass

    # Wait for the API to come up (up to 15 seconds)
    _wait_for_ollama_api(max_wait=15)

    # Kill GUI in case serve triggered it
    _kill_ollama_gui()


def wait_for_ollama():
    """Wait until ollama binary is installed — cancellable"""
    for _ in range(30):
        _check_cancelled()
        if is_ollama_installed():
            return True
        time.sleep(2)
    return False


def pull_model(status_callback=None, progress_callback=None):
    """Pull the AI model with real-time progress feedback — cancellable.
    Captures both stdout AND stderr because different Ollama versions write
    progress to different streams. Uses line-based reading for efficiency
    and falls back to a time-based nudge when the process produces no output
    (e.g. while hashing/verifying large files)."""
    global _active_process
    _check_cancelled()

    if status_callback:
        status_callback("Downloading AI model...")
    if progress_callback:
        progress_callback(55, 3)

    kwargs = {}
    if sys.platform == "win32":
        kwargs.update(_get_platform_subprocess_kwargs())
    else:
        kwargs["preexec_fn"] = os.setsid

    proc = subprocess.Popen(
        ["ollama", "pull", MODEL_NAME],
        stdout=subprocess.PIPE,   # capture stdout — newer Ollama writes here
        stderr=subprocess.PIPE,   # capture stderr — older Ollama writes here
        **kwargs,
    )
    with _active_process_lock:
        _active_process = proc

    line_queue = queue.Queue()

    def _read_stream(stream):
        """Read a stream line-by-line, splitting on \\r or \\n."""
        buf = b""
        try:
            while True:
                chunk = stream.read(256)  # more efficient than byte-by-byte
                if not chunk:
                    break
                for byte in (bytes([b]) for b in chunk):
                    if byte in (b"\r", b"\n"):
                        if buf:
                            line_queue.put(buf.decode("utf-8", errors="replace"))
                            buf = b""
                    else:
                        buf += byte
        except Exception:
            pass
        if buf:
            line_queue.put(buf.decode("utf-8", errors="replace"))

    # Read both streams concurrently so we never miss output
    stdout_reader = threading.Thread(target=_read_stream, args=(proc.stdout,), daemon=True)
    stderr_reader = threading.Thread(target=_read_stream, args=(proc.stderr,), daemon=True)
    stdout_reader.start()
    stderr_reader.start()

    last_output_time = time.time()
    pull_start_time = time.time()   # overall timeout guard
    _cur_pct = [55]  # mutable container for closure

    try:
        while proc.poll() is None:
            if _cancel_event.is_set():
                _kill_process(proc)
                raise RuntimeError("Installation cancelled by user")

            # Hard 45-minute overall timeout — prevents indefinite hang
            if time.time() - pull_start_time > 2700:
                _kill_process(proc)
                raise RuntimeError(
                    "AI model download timed out after 45 minutes.\n"
                    "Check your internet connection and try again."
                )

            # Drain all queued lines
            got_line = False
            while not line_queue.empty():
                try:
                    line = line_queue.get_nowait()
                except queue.Empty:
                    break

                got_line = True
                last_output_time = time.time()

                pct_match = re.search(r'(\d+)%', line)
                size_match = re.search(
                    r'([\d.]+\s*[KMGT]?B)\s*/\s*([\d.]+\s*[KMGT]?B)', line
                )

                if pct_match:
                    pull_pct = int(pct_match.group(1))
                    # Map 0-100% of model pull to 55-95% overall
                    overall_pct = 55 + int(pull_pct * 0.40)
                    _cur_pct[0] = overall_pct
                    if progress_callback:
                        progress_callback(min(overall_pct, 95), 3)

                if size_match and status_callback:
                    status_callback(
                        f"Downloading AI model... "
                        f"{size_match.group(1)} / {size_match.group(2)}"
                    )
                elif "pulling manifest" in line.lower() and status_callback:
                    status_callback("Downloading AI model — fetching manifest...")
                elif "verifying" in line.lower() and status_callback:
                    status_callback("Verifying AI model integrity...")
                elif "writing" in line.lower() and status_callback:
                    status_callback("Writing AI model to disk...")
                elif "success" in line.lower() and status_callback:
                    status_callback("AI model ready!")

            # Fallback nudge: if no output for >4 s, inch the bar forward
            # so the UI never appears frozen (common during SHA verification).
            if not got_line:
                idle = time.time() - last_output_time
                if idle > 4 and _cur_pct[0] < 94:
                    _cur_pct[0] = min(_cur_pct[0] + 0.15, 94)
                    if progress_callback:
                        progress_callback(int(_cur_pct[0]), 3)
                    if status_callback and int(idle) % 20 == 0:
                        status_callback("Downloading AI model — please wait...")

            time.sleep(0.3)

        stdout_reader.join(timeout=5)
        stderr_reader.join(timeout=5)

        if proc.returncode != 0:
            # Collect any remaining stderr for error context
            remaining = ""
            while not line_queue.empty():
                try:
                    remaining += line_queue.get_nowait() + "\n"
                except queue.Empty:
                    break
            hint = remaining.strip() or "Unknown error"
            if "could not connect" in hint.lower():
                raise RuntimeError(
                    "Could not connect to Ollama server.\n"
                    "The service may not be running. Try clicking 'Retry Setup'."
                )
            raise RuntimeError(
                f"Failed to download AI model ({MODEL_NAME}).\n{hint}"
            )
    finally:
        with _active_process_lock:
            _active_process = None


def uninstall_ollama():
    """Attempt to remove/uninstall Ollama (cleanup on cancel)"""
    system = platform.system()
    try:
        if system == "Windows":
            _win_kw = _get_platform_subprocess_kwargs()
            subprocess.run(
                ["taskkill", "/F", "/IM", "ollama.exe"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **_win_kw,
            )
            subprocess.run(
                ["taskkill", "/F", "/IM", "ollama app.exe"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **_win_kw,
            )
            # Also kill any running OllamaSetup.exe
            subprocess.run(
                ["taskkill", "/F", "/IM", "OllamaSetup.exe"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                **_win_kw,
            )
            time.sleep(1)
            ollama_dir = os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama"
            )
            if os.path.isdir(ollama_dir):
                shutil.rmtree(ollama_dir, ignore_errors=True)
            models_dir = os.path.join(
                os.environ.get("USERPROFILE", ""), ".ollama"
            )
            if os.path.isdir(models_dir):
                shutil.rmtree(models_dir, ignore_errors=True)
        elif system == "Linux":
            subprocess.run(
                ["pkill", "-f", "ollama"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            time.sleep(1)
            for path in ["/usr/local/bin/ollama", "/usr/bin/ollama"]:
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except PermissionError:
                        subprocess.run(
                            ["sudo", "rm", "-f", path],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        )
            models_dir = os.path.expanduser("~/.ollama")
            if os.path.isdir(models_dir):
                shutil.rmtree(models_dir, ignore_errors=True)
        elif system == "Darwin":
            subprocess.run(
                ["pkill", "-f", "Ollama"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            time.sleep(1)
            for path in ["/Applications/Ollama.app", os.path.expanduser("~/.ollama")]:
                if os.path.exists(path):
                    shutil.rmtree(path, ignore_errors=True)
            if os.path.exists("/usr/local/bin/ollama"):
                try:
                    os.remove("/usr/local/bin/ollama")
                except PermissionError:
                    pass
    except Exception:
        pass  # Best-effort cleanup


def ensure_ollama_ready(status_callback=None, progress_callback=None):
    """
    Full pipeline: install Ollama + pull model.
    status_callback(message)         — update status text
    progress_callback(percent, step) — update progress bar (0-100)
    Steps: 1=Download  2=Install/Wait  3=Pull model  4=Done

    Download progress is real (based on bytes downloaded).
    """

    if is_ollama_installed():
        # Already installed — fix permissions if needed, then check model
        _fix_ollama_permissions()
        if progress_callback:
            progress_callback(55, 3)
        if status_callback:
            status_callback("Ollama found. Checking AI model...")

        # Start serve if not running
        _start_ollama_serve()

        try:
            result = subprocess.run(
                ["ollama", "list"],
                capture_output=True, text=True, timeout=10,
                **_get_platform_subprocess_kwargs(),
            )
            if MODEL_NAME not in result.stdout:
                pull_model(status_callback, progress_callback)
        except Exception:
            pull_model(status_callback, progress_callback)

        if progress_callback:
            progress_callback(100, 4)
        if status_callback:
            status_callback("AI engine ready")
        return True

    # ── Check if binary exists but is broken (bad permissions, segfault, incomplete install) ──
    ollama_exe, _, _ = get_ollama_paths()
    if os.path.exists(ollama_exe) and not is_ollama_installed():
        if status_callback:
            status_callback("Ollama binary found but not working — repairing...")
        if progress_callback:
            progress_callback(5, 1)
        # Try fixing permissions first
        _fix_ollama_permissions()
        if is_ollama_installed():
            # Permissions fixed — skip reinstall, jump to model check
            if progress_callback:
                progress_callback(55, 3)
            if status_callback:
                status_callback("Ollama repaired. Checking AI model...")
            _start_ollama_serve()
            try:
                result = subprocess.run(
                    ["ollama", "list"],
                    capture_output=True, text=True, timeout=10,
                    **_get_platform_subprocess_kwargs(),
                )
                if MODEL_NAME not in result.stdout:
                    pull_model(status_callback, progress_callback)
            except Exception:
                pull_model(status_callback, progress_callback)
            if progress_callback:
                progress_callback(100, 4)
            if status_callback:
                status_callback("AI engine ready")
            return True
        # Still broken — clean up the broken install and fall through to reinstall
        if status_callback:
            status_callback("Removing broken Ollama installation...")
        try:
            sudo_cmd = _get_sudo_cmd()
            subprocess.run(
                sudo_cmd + ["rm", "-rf", ollama_exe, "/usr/local/lib/ollama"],
                capture_output=True, timeout=30,
            )
        except Exception:
            pass

    # ── Step 1 + 2: Download installer + run it ──
    # (install functions report their own progress from 5% to ~40%)
    _check_cancelled()
    if progress_callback:
        progress_callback(2, 1)
    if status_callback:
        status_callback("Starting download...")

    install_ollama_silently(status_callback, progress_callback)

    # Kill Ollama GUI/tray that may auto-launch after install
    _kill_ollama_gui()

    # ── Wait for binary to appear ──
    _check_cancelled()
    if progress_callback:
        progress_callback(45, 2)
    if status_callback:
        status_callback("Waiting for Ollama to become available...")

    if not wait_for_ollama():
        raise RuntimeError(
            "Ollama binary not found after installation. "
            "Please check your internet connection and try again."
        )

    if progress_callback:
        progress_callback(50, 2)
    if status_callback:
        status_callback("Starting Ollama service...")

    # Start the serve process and wait for API
    _start_ollama_serve()

    # Verify the API is actually ready before pulling
    if not _wait_for_ollama_api(max_wait=15):
        raise RuntimeError(
            "Ollama installed but the service failed to start.\n"
            "Try clicking 'Retry Setup', or run in terminal:\n"
            "  ollama serve"
        )

    _check_cancelled()
    if progress_callback:
        progress_callback(55, 2)
    if status_callback:
        status_callback("Downloading AI model...")

    # ── Step 3: Pull model ──
    pull_model(status_callback, progress_callback)

    _check_cancelled()
    if progress_callback:
        progress_callback(95, 3)

    # ── Step 4: Done ──
    if progress_callback:
        progress_callback(100, 4)
    if status_callback:
        status_callback("AI engine ready")

    return True
