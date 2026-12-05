"""github.py: "publish yourself to GitHub", "check GitHub" (uses git and the GitHub sign-in on this PC)."""
from router import tool, Skip
import publisher

def _publish_preview():
    p = publisher.plan()
    notes = (p["notes"][:700] + ("…" if len(p["notes"]) > 700 else "")) if p["notes"] else "(no notes in CHANGELOG.md)"
    where = p["repo"] if p["exists"] else f"{p['repo']} (I'll download a copy there first)"
    return (f"Publish Scarlett {p['version']} to GitHub?\n\nRepo: {p['remote']}\nLocal copy: {where}\n"
            f"Tag: {p['tag']}\n\n{notes}\n\nYour settings, keys, history and logs are never uploaded. "
            "A GitHub sign-in window may pop up on the PC.")

@tool("publish_to_github", "Publish this version of Scarlett to the user's GitHub repo (commit, version tag, push), so GitHub "
      "builds the release that every copy of Scarlett updates from.", dangerous=True, explain=_publish_preview)
def publish_to_github():
    try: return publisher.publish()
    except publisher.PublishError as e: return f"Publishing didn't finish: {e}"

@tool("check_github", "What's on the user's GitHub repo: latest change, newest release, and whether the automatic tests passed.")
def check_github():
    return publisher.status()
