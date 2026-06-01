import base64
import requests

GITHUB_API = "https://api.github.com"


def create_folder(token, username, repo, folder_name):
    """
    GitHub folders are created by adding a .gitkeep file
    """
    path = f"{folder_name}/.gitkeep"
    url = f"{GITHUB_API}/repos/{username}/{repo}/contents/{path}"

    headers = {"Authorization": f"token {token}"}

    data = {
        "message": "Uploaded via Avex",
        "content": base64.b64encode(b"").decode()
    }

    r = requests.put(url, headers=headers, json=data, timeout=30)

    if r.status_code not in (200, 201):
        raise Exception("❌ Failed to create folder (already exists?)")

    return f"📁 Folder '{folder_name}' created successfully."


def create_file(token, username, repo, file_name, content):
    url = f"{GITHUB_API}/repos/{username}/{repo}/contents/{file_name}"

    headers = {"Authorization": f"token {token}"}

    encoded = base64.b64encode(content.encode()).decode()

    data = {
        "message": "Uploaded via Avex",
        "content": encoded
    }

    r = requests.put(url, headers=headers, json=data, timeout=30)

    if r.status_code not in (200, 201):
        raise Exception("❌ Failed to create file (already exists?)")

    return f"📄 File '{file_name}' created successfully."
