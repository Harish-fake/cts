import requests

GITHUB_API = "https://api.github.com"

def get_repositories(username, token):
    """Fetch repositories for the authenticated user.
    Uses /user/repos (authenticated endpoint) which works reliably
    regardless of whether the stored username matches the GitHub login."""
    headers = {"Authorization": f"token {token}"}
    try:
        # Use the authenticated endpoint — lists all repos the token can access
        r = requests.get(
            f"{GITHUB_API}/user/repos",
            headers=headers,
            params={"per_page": 100, "sort": "updated", "affiliation": "owner"},
            timeout=30,
        )
    except requests.exceptions.ConnectionError:
        raise Exception("Cannot reach GitHub — check your internet connection")
    except requests.exceptions.Timeout:
        raise Exception("GitHub request timed out — try again")
    except Exception as e:
        raise Exception(f"Network error: {e}")

    if r.status_code == 401:
        raise Exception(
            "GitHub token is invalid or expired.\n"
            "Please delete this account and re-add it with a valid token."
        )
    if r.status_code == 403:
        raise Exception(
            "Token lacks permission to list repositories.\n"
            "Please use a token with the 'repo' scope."
        )
    if r.status_code != 200:
        raise Exception(f"Failed to fetch repositories (HTTP {r.status_code})")

    repos = r.json()
    return [(repo["name"], repo["html_url"]) for repo in repos]
