"""Write the single-file HTML dashboard (works offline, no CDN, no API calls)."""
import json
import os

TEMPLATE = os.path.join(os.path.dirname(__file__), "templates", "dashboard.html")


def public_data(B):
    return {k: v for k, v in B.items() if not k.startswith("_")}


def build_dashboard(B, path):
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    data = json.dumps(public_data(B), ensure_ascii=False, default=str).replace("</", "<\\/")
    title = f"{B['company']} - Finance dashboard"
    html = html.replace("__TITLE__", title.replace("<", "")).replace("__DATA__", data)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
