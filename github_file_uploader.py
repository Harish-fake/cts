import base64
import os
import requests

GITHUB_API = "https://api.github.com"

# GitHub Contents API hard limit: 50 MB per file
_MAX_FILE_BYTES = 50 * 1024 * 1024


def _get_file_sha(token, username, repo, repo_path):
    """Return the blob SHA of an existing file in the repo, or None if absent."""
    headers = {"Authorization": f"token {token}"}
    r = requests.get(
        f"{GITHUB_API}/repos/{username}/{repo}/contents/{repo_path}",
        headers=headers,
        timeout=30,
    )
    if r.status_code == 200:
        return r.json().get("sha")
    return None


def upload_file_to_repo(token, username, repo, file_path, repo_path=None):
    """Upload (or update) a single file to a GitHub repository.

    Args:
        token      – GitHub personal access token
        username   – GitHub username / org
        repo       – Repository name
        file_path  – Absolute local path to the file
        repo_path  – Destination path inside the repo (defaults to bare filename)
    """
    if not os.path.isfile(file_path):
        return "❌ File does not exist."

    file_size = os.path.getsize(file_path)
    if file_size > _MAX_FILE_BYTES:
        mb = file_size / (1024 * 1024)
        return (
            f"❌ File is too large ({mb:.1f} MB). "
            "GitHub API limit is 50 MB per file. Use the project upload instead."
        )

    # Normalise to forward-slashes for the GitHub API
    dest = (repo_path if repo_path else os.path.basename(file_path)).replace("\\", "/")

    with open(file_path, "rb") as f:
        content = base64.b64encode(f.read()).decode()

    url = f"{GITHUB_API}/repos/{username}/{repo}/contents/{dest}"
    headers = {"Authorization": f"token {token}"}

    # If the file already exists we must include its SHA to update it
    existing_sha = _get_file_sha(token, username, repo, dest)

    data = {"message": "Uploaded via Avex", "content": content}
    if existing_sha:
        data["sha"] = existing_sha

    try:
        r = requests.put(url, headers=headers, json=data, timeout=60)
    except requests.exceptions.ConnectionError:
        return "❌ Cannot reach GitHub — check your internet connection"
    except requests.exceptions.Timeout:
        return "❌ Upload timed out — try again"
    except Exception as e:
        return f"❌ Network error: {e}"

    if r.status_code not in (200, 201):
        api_msg = r.json().get("message", "Unknown error")
        return f"❌ Upload failed: {api_msg}"

    action = "Updated" if existing_sha else "Uploaded"
    return f"✅ File {action} successfully\n🔗 {r.json()['content']['html_url']}"


def upload_folder_to_repo(token, username, repo, folder_path, status_callback=None):
    """Upload an entire local folder to a GitHub repository.

    Preserves relative directory structure.  Files larger than 50 MB are
    skipped automatically (GitHub API hard limit).
    """
    if not os.path.isdir(folder_path):
        return "❌ Folder does not exist."

    uploaded = 0
    skipped = []
    errors = []

    for root, _dirs, files in os.walk(folder_path):
        for fname in files:
            local_path = os.path.join(root, fname)
            rel_path = os.path.relpath(local_path, folder_path).replace("\\", "/")

            file_size = os.path.getsize(local_path)
            if file_size > _MAX_FILE_BYTES:
                mb = file_size / (1024 * 1024)
                skipped.append(f"{rel_path} ({mb:.1f} MB)")
                continue

            if status_callback:
                status_callback(f"Uploading {rel_path}...")

            try:
                result = upload_file_to_repo(
                    token, username, repo, local_path, repo_path=rel_path
                )
                if result.startswith("❌"):
                    errors.append(f"{rel_path}: {result}")
                else:
                    uploaded += 1
            except Exception as exc:
                errors.append(f"{rel_path}: {exc}")

    lines = [f"✅ {uploaded} file(s) uploaded to github.com/{username}/{repo}"]
    if skipped:
        lines.append(
            f"⚠️  {len(skipped)} file(s) skipped (>50 MB): {', '.join(skipped)}"
        )
    if errors:
        lines.append(f"❌ {len(errors)} file(s) failed:\n" + "\n".join(errors))

    return "\n".join(lines)
