import os

# Use cross-platform home directory with Projects subfolder
# Users can change this to their preferred projects location
PROJECTS_PATH = os.path.join(os.path.expanduser("~"), "Projects")

def get_last_project():
    if not os.path.exists(PROJECTS_PATH):
        return "❌ Projects folder not found."

    projects = [
        os.path.join(PROJECTS_PATH, d)
        for d in os.listdir(PROJECTS_PATH)
        if os.path.isdir(os.path.join(PROJECTS_PATH, d))
    ]

    if not projects:
        return "❌ No projects found."

    latest_project = max(projects, key=os.path.getmtime)

    project_name = os.path.basename(latest_project)

    return f"📁 Your last project was **{project_name}**"
