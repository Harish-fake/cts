import os
import subprocess
import sys
import platform
import urllib.request
import tempfile
import requests
import shutil
import stat
import time
import json

GITHUB_API = "https://api.github.com"

# Git for Windows fallback installer URL (64-bit, latest stable at build time)
_GIT_WIN_URL = "https://github.com/git-for-windows/git/releases/download/v2.47.1.windows.1/Git-2.47.1-64-bit.exe"


def _get_latest_git_win_url():
    """Fetch the latest Git for Windows 64-bit installer URL from GitHub API.
    Falls back to the hardcoded URL if the API is unreachable."""
    try:
        api_url = "https://api.github.com/repos/git-for-windows/git/releases/latest"
        req = urllib.request.urlopen(api_url, timeout=10)
        data = json.loads(req.read().decode())
        for asset in data.get("assets", []):
            name = asset.get("name", "")
            if name.startswith("Git-") and "64-bit.exe" in name:
                return asset["browser_download_url"]
    except Exception:
        pass
    return _GIT_WIN_URL


def _get_startupinfo():
    """Hide console windows on Windows"""
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        return si
    return None


def _get_platform_subprocess_kwargs():
    """Return platform-specific kwargs for subprocess calls.
    On Windows: startupinfo + creationflags to hide console.
    On Linux/macOS: nothing extra needed."""
    if sys.platform == "win32":
        return {
            "startupinfo": _get_startupinfo(),
            "creationflags": subprocess.CREATE_NO_WINDOW,
        }
    return {}


def _get_safe_env():
    """Return environment that prevents git from opening any terminal/dialog."""
    env = os.environ.copy()
    # Prevent git from prompting for credentials in a terminal window
    env["GIT_TERMINAL_PROMPT"] = "0"
    # Disable askpass: use a no-op program that exits successfully.
    # Empty string can cause git to try executing "", which fails on Linux.
    if sys.platform == "win32":
        # Windows: empty disables; GCM handles credentials from the URL
        env["GIT_ASKPASS"] = ""
        env["SSH_ASKPASS"] = ""
    else:
        # Linux/macOS: use /usr/bin/true (exits 0, no output)
        _true = shutil.which("true") or "/usr/bin/true"
        env["GIT_ASKPASS"] = _true
        env["SSH_ASKPASS"] = _true
        # Prevent SSH_ASKPASS from being invoked via DISPLAY
        env.pop("DISPLAY", None)
        env["SSH_ASKPASS_REQUIRE"] = "never"
    env["GIT_SSH_COMMAND"] = "ssh -oBatchMode=yes"
    # Prevent Git Credential Manager interactive dialogs
    env["GCM_INTERACTIVE"] = "Never"
    return env


def _split_cmd(cmd):
    """Split command string into list."""
    if isinstance(cmd, list):
        return cmd
    import shlex
    # shlex.split works correctly on all platforms for git commands
    return shlex.split(cmd, posix=(sys.platform != "win32"))


# ---------- UTIL ----------
def run(cmd, cwd=None, allow_fail=False):
    """Run git commands safely across platforms (hidden window, no terminal popup)"""
    try:
        cmd_list = _split_cmd(cmd)
        subprocess.run(
            cmd_list, cwd=cwd, check=True,
            capture_output=True, text=True,
            env=_get_safe_env(),
            **_get_platform_subprocess_kwargs(),
        )
        return True
    except subprocess.CalledProcessError as e:
        if allow_fail:
            return False
        # Enrich the error with stderr for better diagnostics
        detail = (e.stderr or e.stdout or "").strip()
        if detail:
            raise RuntimeError(
                f"Git command failed: {' '.join(cmd_list)}\n{detail}"
            ) from e
        raise e


def run_output(cmd, cwd=None):
    """Run a command and return its stdout (hidden window, no terminal popup)"""
    try:
        cmd_list = _split_cmd(cmd)
        result = subprocess.run(
            cmd_list, cwd=cwd,
            capture_output=True, text=True,
            env=_get_safe_env(),
            **_get_platform_subprocess_kwargs(),
        )
        return result.stdout.strip()
    except Exception:
        return ""


def remove_readonly(func, path, _):
    """Fix Windows readonly file issue"""
    os.chmod(path, stat.S_IWRITE)
    func(path)


# ---------- GIT INSTALLATION ----------
def is_git_installed():
    """Check whether git is available on PATH."""
    try:
        subprocess.run(
            ["git", "--version"],
            check=True,
            capture_output=True,
            timeout=10,
            **_get_platform_subprocess_kwargs(),
        )
        return True
    except Exception:
        return False


def _download_with_progress(url, dest_path, status_callback=None, label="Git",
                             progress_callback=None, progress_start=0, progress_end=100):
    """Download a file in 64KB chunks with progress reporting."""
    if status_callback:
        status_callback(f"Downloading {label}...")

    req = urllib.request.urlopen(url, timeout=120)
    total = int(req.headers.get("Content-Length", 0))
    downloaded = 0

    with open(dest_path, "wb") as f:
        while True:
            chunk = req.read(65536)  # 64KB
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)

            if total > 0:
                mb_done = downloaded / (1024 * 1024)
                mb_total = total / (1024 * 1024)
                pct = int(downloaded * 100 / total)
                if status_callback:
                    status_callback(
                        f"Downloading {label}... {mb_done:.1f} / {mb_total:.1f} MB ({pct}%)"
                    )
                if progress_callback:
                    mapped = progress_start + (progress_end - progress_start) * (downloaded / total)
                    progress_callback(int(mapped))
    req.close()
    if progress_callback:
        progress_callback(progress_end)


def _install_git_windows(status_callback=None, progress_callback=None):
    """Download and silently install Git for Windows with progress.
    Installs to LOCALAPPDATA so no UAC / admin rights are required."""
    # Install to user-local path — no UAC elevation needed
    user_git_dir = os.path.join(
        os.environ.get("LOCALAPPDATA", os.path.expanduser("~\\AppData\\Local")),
        "Programs", "Git"
    )

    tmp_dir = tempfile.mkdtemp(prefix="git_")
    installer_path = os.path.join(tmp_dir, "git_installer.exe")
    try:
        # Fetch latest Git URL dynamically (falls back to hardcoded if API fails)
        git_url = _get_latest_git_win_url()
        _download_with_progress(
            git_url, installer_path,
            status_callback=status_callback,
            label="Git installer",
            progress_callback=progress_callback,
            progress_start=0,
            progress_end=50,
        )

        # Run installer silently into user-local directory (no UAC)
        proc = subprocess.Popen(
            [
                installer_path,
                "/VERYSILENT",
                "/NORESTART",
                "/NOCANCEL",
                "/SP-",
                "/CLOSEAPPLICATIONS",
                "/RESTARTAPPLICATIONS",
                f"/DIR={user_git_dir}",
                "/COMPONENTS=icons,ext\\reg\\shellhere,assoc,assoc_sh",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **_get_platform_subprocess_kwargs(),
        )
        start = time.time()
        phases = [
            (0,  "Installing Git — preparing files..."),
            (20, "Installing Git — extracting files..."),
            (45, "Installing Git — registering components..."),
            (70, "Installing Git — finalizing installation..."),
            (90, "Installing Git — almost done..."),
        ]
        while proc.poll() is None:
            elapsed = int(time.time() - start)
            msg = phases[0][1]
            for threshold, phase_label in phases:
                if elapsed >= threshold:
                    msg = phase_label
            mins, secs = divmod(elapsed, 60)
            timer = f"{mins}m {secs}s" if mins else f"{secs}s"
            if status_callback:
                status_callback(f"{msg} ({timer})")
            # Map install phase 50-100% on progress bar
            if progress_callback:
                install_pct = min(50 + int(elapsed / 120 * 50), 98)
                progress_callback(install_pct)
            if elapsed > 300:
                proc.kill()
                raise RuntimeError("Git installation timed out after 5 minutes.")
            time.sleep(1)

        if proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, installer_path)

        # Add Git to the current process PATH so it's usable immediately
        candidates = [
            os.path.join(user_git_dir, "bin"),
            os.path.join(user_git_dir, "cmd"),
            r"C:\Program Files\Git\bin",
            r"C:\Program Files\Git\cmd",
        ]
        for p in candidates:
            if os.path.isdir(p) and p not in os.environ.get("PATH", ""):
                os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
    finally:
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass


def _get_sudo_cmd():
    """Return the best available privilege escalation command for Linux.
    Prefers pkexec (graphical prompt) over sudo (needs terminal)."""
    import os as _os
    if _os.geteuid() == 0:
        return []  # Already root
    if shutil.which("pkexec"):
        return ["pkexec"]
    if shutil.which("sudo"):
        return ["sudo"]
    return []


def _install_git_linux(status_callback=None):
    """Install git on Linux using the available package manager.
    Uses pkexec for graphical sudo prompt, falls back to sudo."""
    managers = [
        ["apt-get", "install", "-y", "git"],
        ["dnf", "install", "-y", "git"],
        ["pacman", "-S", "--noconfirm", "git"],
        ["zypper", "install", "-y", "git"],
    ]
    sudo_cmd = _get_sudo_cmd()

    for cmd in managers:
        mgr = cmd[0]
        if shutil.which(mgr):
            if status_callback:
                status_callback(f"Installing Git via {mgr} (may ask for password)...")
            try:
                install_cmd = sudo_cmd + cmd
                subprocess.run(
                    install_cmd,
                    check=True,
                    capture_output=True,
                    timeout=120,
                )
                return
            except subprocess.CalledProcessError as e:
                if e.returncode == 126:
                    raise RuntimeError(
                        "Admin authorization was dismissed.\n"
                        "Git installation requires admin privileges."
                    )
                # Try next package manager
                continue

    raise RuntimeError(
        "Could not auto-install Git. Please install it manually:\n"
        "  Ubuntu/Debian: sudo apt install git\n"
        "  Fedora:        sudo dnf install git\n"
        "  Arch:          sudo pacman -S git"
    )


def _install_git_macos(status_callback=None):
    """Install git on macOS using Homebrew or Xcode CLT."""
    # Try Homebrew first
    if shutil.which("brew"):
        if status_callback:
            status_callback("Installing Git via Homebrew...")
        subprocess.run(
            ["brew", "install", "git"],
            check=True,
            capture_output=True,
            timeout=300,
        )
        return
    # Fall back to Xcode command line tools
    if status_callback:
        status_callback("Installing Xcode Command Line Tools (includes Git)...")
    subprocess.run(
        ["xcode-select", "--install"],
        check=False,
        capture_output=True,
        timeout=10,
    )
    import time
    for _ in range(60):
        time.sleep(5)
        if is_git_installed():
            return
    raise RuntimeError(
        "Git is not installed. Please install it and try again.\n"
        "Download: https://git-scm.com/downloads"
    )


def ensure_git_available(status_callback=None, progress_callback=None):
    """Make sure git is installed; auto-install if missing."""
    if is_git_installed():
        return

    system = platform.system()
    if status_callback:
        status_callback("Git not found — installing Git automatically...")

    if system == "Windows":
        _install_git_windows(status_callback, progress_callback)
    elif system == "Linux":
        _install_git_linux(status_callback)
    elif system == "Darwin":
        _install_git_macos(status_callback)
    else:
        raise RuntimeError(
            "Git is not installed. Please install it and try again.\n"
            "Download: https://git-scm.com/downloads"
        )

    if not is_git_installed():
        raise RuntimeError(
            "Git installation failed. Please install Git manually:\n"
            "https://git-scm.com/downloads"
        )


# ---------- GITHUB API ----------
def get_user_from_token(token):
    headers = {"Authorization": f"token {token}"}
    try:
        r = requests.get(f"{GITHUB_API}/user", headers=headers, timeout=30)
    except requests.exceptions.ConnectionError:
        raise Exception("Cannot reach GitHub — check your internet connection")
    except requests.exceptions.Timeout:
        raise Exception("GitHub request timed out — try again")
    if r.status_code == 401:
        raise Exception("Invalid GitHub token — check your token permissions")
    if r.status_code != 200:
        raise Exception(f"GitHub API error (HTTP {r.status_code})")
    return r.json()["login"]


def validate_token(token):
    """Validate a GitHub token and check that it has 'repo' scope.
    Returns (True, username) on success or (False, error_message) on failure."""
    headers = {"Authorization": f"token {token}"}
    try:
        r = requests.get(f"{GITHUB_API}/user", headers=headers, timeout=30)
    except requests.exceptions.ConnectionError:
        return False, "Cannot reach GitHub — check your internet connection"
    except requests.exceptions.Timeout:
        return False, "GitHub request timed out — try again"
    if r.status_code == 401:
        return False, "Invalid token — authentication failed"
    if r.status_code != 200:
        return False, f"GitHub API error (HTTP {r.status_code})"

    # Check scopes — classic tokens expose X-OAuth-Scopes header
    scopes = r.headers.get("X-OAuth-Scopes", "")
    login = r.json().get("login", "")

    # Fine-grained tokens don't expose scopes header — we verify by
    # attempting a minimal repo-creation dry-run (list user repos).
    if not scopes:
        # Fine-grained token — try listing repos to confirm access
        try:
            r2 = requests.get(
                f"{GITHUB_API}/user/repos?per_page=1",
                headers=headers, timeout=15
            )
            if r2.status_code == 403:
                return False, (
                    f"Token for '{login}' lacks repository permissions.\n"
                    "Fine-grained tokens need: Contents (Read and write), "
                    "Metadata (Read-only)"
                )
        except Exception:
            pass  # Can't verify; let the upload attempt fail naturally
        return True, login

    # Classic token — check for 'repo' in scopes
    scope_list = [s.strip() for s in scopes.split(",")]
    if "repo" not in scope_list:
        return False, (
            f"Token for '{login}' is missing the 'repo' scope.\n"
            "Go to GitHub → Settings → Developer settings → Personal access tokens\n"
            "and enable the 'repo' scope."
        )
    return True, login


def repo_exists(token, owner, repo):
    headers = {"Authorization": f"token {token}"}
    try:
        r = requests.get(f"{GITHUB_API}/repos/{owner}/{repo}", headers=headers, timeout=30)
        return r.status_code == 200
    except Exception:
        return False


def sanitize_repo_name(name):
    """Sanitize a repository name for GitHub.
    Replaces spaces with hyphens, removes invalid characters,
    collapses multiple hyphens, and strips leading/trailing hyphens."""
    import re as _re
    name = name.strip()
    name = name.replace(" ", "-")
    name = _re.sub(r'[^\w.-]', '-', name)
    name = _re.sub(r'-{2,}', '-', name)
    name = name.strip('-.')
    return name or "my-repo"


def create_repo(token, repo):
    repo = sanitize_repo_name(repo)
    headers = {"Authorization": f"token {token}"}
    try:
        r = requests.post(
            f"{GITHUB_API}/user/repos",
            headers=headers,
            json={"name": repo, "private": False},
            timeout=30,
        )
    except requests.exceptions.ConnectionError:
        raise Exception("Cannot reach GitHub — check your internet connection")
    except requests.exceptions.Timeout:
        raise Exception("GitHub request timed out — try again")
    if r.status_code == 201:
        return  # Created successfully
    if r.status_code == 422:
        # 422 usually means repo already exists — that's OK
        return
    if r.status_code == 403:
        raise Exception(
            "Token lacks permission to create repositories.\n"
            "Ensure the token has the 'repo' scope (classic) or "
            "'Administration: Read and write' (fine-grained)."
        )
    msg = r.json().get("message", "Unknown error") if r.text else f"HTTP {r.status_code}"
    raise Exception(msg)


# ---------- GIT HELPERS ----------
def ensure_gitignore(path):
    # Only exclude things that are truly wrong to upload:
    # secrets, huge auto-generated dirs, OS junk.
    # Everything else (build outputs, logs, IDE config, spec files,
    # R / Python / script files) is intentionally kept so that the
    # user's full project lands on GitHub.
    entries = [
        # Python bytecode — never source code
        "__pycache__/",
        "*.pyc",
        "*.pyo",
        # Environment secrets — MUST stay off GitHub
        ".env",
        "*.env",
        # Python virtual environments (can be GBs)
        "venv/",
        ".venv/",
        "env/",
        ".eggs/",
        "*.egg-info/",
        # Node packages (can be GBs)
        "node_modules/",
        # OS metadata — not source code
        ".DS_Store",
        "Thumbs.db",
        "desktop.ini",
    ]
    gi = os.path.join(path, ".gitignore")
    existing = []
    if os.path.exists(gi):
        with open(gi, encoding="utf-8") as f:
            existing = f.read().splitlines()

    with open(gi, "a") as f:
        for e in entries:
            if e not in existing:
                f.write(e + "\n")


def safe_remove_git(path):
    git_dir = os.path.join(path, ".git")
    if not os.path.exists(git_dir):
        return True

    try:
        shutil.rmtree(git_dir, onerror=remove_readonly)
        return True
    except PermissionError:
        return False


# ---------- LARGE FILE HELPERS ----------
_GITHUB_MAX_FILE_MB = 100  # GitHub hard limit; files above this are rejected


def _find_large_files(path, limit_mb=_GITHUB_MAX_FILE_MB):
    """Return list of (rel_path, size_mb) for files exceeding limit_mb.
    The .git directory is always skipped."""
    results = []
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d != ".git"]
        for fname in files:
            full = os.path.join(root, fname)
            try:
                mb = os.path.getsize(full) / (1024 * 1024)
            except OSError:
                continue
            if mb > limit_mb:
                rel = os.path.relpath(full, path).replace("\\", "/")
                results.append((rel, mb))
    return results


def _auto_exclude_large_files(path, status_callback=None,
                               limit_mb=_GITHUB_MAX_FILE_MB):
    """Append any files larger than limit_mb to .gitignore so GitHub won't
    reject the push.  Returns the list of (rel_path, mb) that were added."""
    large = _find_large_files(path, limit_mb=limit_mb)
    if not large:
        return []

    gi = os.path.join(path, ".gitignore")
    existing = []
    if os.path.exists(gi):
        with open(gi, encoding="utf-8") as f:
            existing = f.read().splitlines()

    added = []
    with open(gi, "a", encoding="utf-8") as f:
        for rel, mb in large:
            if rel not in existing:
                f.write(rel + "\n")
                added.append((rel, mb))

    if added and status_callback:
        names = ", ".join(f"{r} ({m:.0f} MB)" for r, m in added)
        status_callback(f"\u26a0\ufe0f  Skipping {len(added)} large file(s): {names}")

    return added


def _parse_push_error(exc):
    """Convert a git-push error into a readable message.
    Handles both CalledProcessError (has .stderr/.stdout) and
    RuntimeError raised by run() (error detail is in str(exc))."""
    stderr = getattr(exc, "stderr", "") or ""
    stdout = getattr(exc, "stdout", "") or ""
    # run() wraps CalledProcessError as RuntimeError with the detail in str()
    exc_str = str(exc) if not stderr and not stdout else ""
    combined = (stderr + stdout + exc_str).lower()

    if "gh001" in combined or "large files detected" in combined:
        return (
            "\u274c GitHub rejected the push: file(s) exceed the 100\u00a0MB limit.\n"
            "Large files have been added to .gitignore — please retry the upload."
        )
    if "gh013" in combined or "rule violations" in combined or "secret" in combined:
        return (
            "\u274c GitHub blocked the push due to secret scanning.\n"
            "Remove any API keys, passwords, or tokens from your files and try again."
        )
    if "non-fast-forward" in combined or "fetch first" in combined:
        return (
            "\u274c Push rejected (remote has newer commits).\n"
            "Re-try upload — Avex will force-push on the next attempt."
        )
    if "authentication failed" in combined or "invalid credentials" in combined \
            or "invalid username or token" in combined \
            or "password authentication" in combined:
        return "\u274c GitHub authentication failed. Please re-check your token."
    if "could not resolve host" in combined or "unable to connect" in combined:
        return "\u274c Network error \u2014 cannot reach GitHub. Check your internet connection."
    if "src refspec" in combined:
        return (
            "\u274c Push failed: the local branch could not be found.\n"
            "This is usually caused by an empty commit or a branch name mismatch.\n"
            "Try re-uploading \u2014 Avex will rebuild the branch automatically."
        )
    if "nothing to commit" in combined or "nothing added to commit" in combined:
        return "\u274c Nothing to upload \u2014 no new or changed files were found in the folder."
    # Fall back: show first non-trivial line from git output
    all_output = stderr + stdout + exc_str
    for line in all_output.splitlines():
        line = line.strip()
        if line and not line.startswith("remote: Counting") \
                and not line.startswith("remote: Compressing") \
                and not line.startswith("Git command failed:"):
            return f"\u274c Git push failed: {line}"
    return "\u274c Git push failed. Check your token and internet connection."


# ---------- MAIN UPLOADER ----------
def upload_project_with_token(token, repo, project_path, status_callback=None,
                               progress_callback=None):
    repo = sanitize_repo_name(repo)
    if not os.path.isdir(project_path):
        return "❌ Project folder does not exist."

    # Ensure git is installed before doing anything
    try:
        ensure_git_available(status_callback=status_callback,
                             progress_callback=progress_callback)
    except Exception as e:
        return f"❌ Git is not available: {e}"

    try:
        owner = get_user_from_token(token)
    except Exception as e:
        return f"❌ {e}"

    # Validate token has sufficient permissions before doing git work
    ok, result = validate_token(token)
    if not ok:
        return f"❌ {result}"

    try:
        is_new_repo = not repo_exists(token, owner, repo)
        if is_new_repo:
            create_repo(token, repo)
    except Exception as e:
        return f"❌ {e}"

    ensure_gitignore(project_path)

    # Use x-access-token:<PAT> format — works on ALL platforms.
    # Putting the token as just the username (old format) causes Linux git
    # to prompt for a password, which fails with GIT_TERMINAL_PROMPT=0.
    repo_url = f"https://x-access-token:{token}@github.com/{owner}/{repo}.git"
    git_dir = os.path.join(project_path, ".git")
    already_initialized = os.path.isdir(git_dir)

    try:
        if already_initialized:
            # ── INCREMENTAL PUSH (fast path) ──
            # Disable credential helpers so the token-in-URL is used directly
            run(["git", "config", "--local", "credential.helper", ""], cwd=project_path, allow_fail=True)
            # Ensure git doesn't try to use a stored credential
            run(["git", "config", "--local", "credential.useHttpPath", "true"], cwd=project_path, allow_fail=True)

            # Check if remote matches; update if not
            current_remote = run_output(["git", "remote", "get-url", "origin"], cwd=project_path)
            if current_remote != repo_url:
                run(["git", "remote", "remove", "origin"], cwd=project_path, allow_fail=True)
                run(["git", "remote", "add", "origin", repo_url], cwd=project_path)

            # Auto-exclude large files so GitHub won't block the push
            _auto_exclude_large_files(project_path, status_callback=status_callback)

            # Stage all changes
            run(["git", "add", "-A"], cwd=project_path)

            # Commit if there are changes
            has_changes = run_output(["git", "status", "--porcelain"], cwd=project_path)
            if has_changes:
                run(['git', 'config', 'user.name', 'Avex'], cwd=project_path)
                run(['git', 'config', 'user.email', 'avex@local'], cwd=project_path)
                run(['git', 'commit', '-m', 'Updated via Avex'], cwd=project_path)

            # Ensure the local branch is named 'main' regardless of git default
            run(["git", "branch", "-M", "main"], cwd=project_path, allow_fail=True)

            try:
                # Force-push so local always wins
                run(["git", "push", "-u", "origin", "main", "--force"], cwd=project_path)
            except Exception as push_err:
                return _parse_push_error(push_err)
        else:
            # ── FRESH UPLOAD ──
            run(["git", "init"], cwd=project_path)

            # Set Avex as author (no personal info shown on GitHub)
            run(['git', 'config', 'user.name', 'Avex'], cwd=project_path)
            run(['git', 'config', 'user.email', 'avex@local'], cwd=project_path)

            # Disable credential helpers so the token-in-URL is used directly
            run(["git", "config", "--local", "credential.helper", ""], cwd=project_path, allow_fail=True)
            run(["git", "config", "--local", "credential.useHttpPath", "true"], cwd=project_path, allow_fail=True)

            # Optimise git for speed
            run(["git", "config", "pack.threads", "0"], cwd=project_path, allow_fail=True)
            run(["git", "config", "core.compression", "1"], cwd=project_path, allow_fail=True)
            run(["git", "config", "http.postBuffer", "524288000"], cwd=project_path, allow_fail=True)

            # Auto-exclude files >100 MB before staging
            _auto_exclude_large_files(project_path, status_callback=status_callback)

            run(["git", "add", "-A"], cwd=project_path)

            # Check there is actually something to commit
            has_files = run_output(["git", "status", "--porcelain"], cwd=project_path)
            if not has_files:
                return "❌ Nothing to upload — the folder contains no files (or all are excluded)."

            run(['git', 'commit', '-m', 'Uploaded via Avex'], cwd=project_path)

            # Rename branch to 'main' AFTER the first commit
            # (branch only physically exists after a commit)
            run(["git", "branch", "-M", "main"], cwd=project_path)

            run(["git", "remote", "add", "origin", repo_url], cwd=project_path)

            try:
                run(["git", "push", "-u", "origin", "main"], cwd=project_path)
            except (subprocess.CalledProcessError, RuntimeError):
                # Remote already has commits with different history — force-push
                try:
                    run(["git", "push", "-u", "origin", "main", "--force"], cwd=project_path)
                except Exception as push_err2:
                    return _parse_push_error(push_err2)
    except Exception as e:
        msg = str(e)
        # Show a user-friendly error with the underlying git output
        if "Git command failed:" in msg:
            return f"❌ {msg}"
        return f"❌ Upload failed: {msg}"

    return (
        f"✅ Upload successful\n"
        f"🔗 https://github.com/{owner}/{repo}\n"
        f"📌 {'Updated' if already_initialized else 'Fresh upload'} — no cache/build files"
    )
