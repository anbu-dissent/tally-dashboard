"""Write the single-file HTML dashboard (works offline: fonts embedded, no CDN, no API calls)."""
import base64
import json
import os

HERE = os.path.dirname(__file__)
TEMPLATE = os.path.join(HERE, "templates", "dashboard.html")
FONTS = [("Sora", "normal", 300, "sora-latin-300-normal.woff2"), ("Sora", "normal", 400, "sora-latin-400-normal.woff2"),
         ("Sora", "normal", 600, "sora-latin-600-normal.woff2")]


def _font_css():
    out = []
    for fam, style, weight, fn in FONTS:
        p = os.path.join(HERE, "static", "fonts", fn)
        if os.path.exists(p):
            with open(p, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            out.append(f"@font-face{{font-family:{fam};font-style:{style};font-weight:{weight};"
                       f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "\n  ".join(out)


def public_data(B, detail_rows=None):
    D = {k: v for k, v in B.items() if not k.startswith("_")}
    if detail_rows is not None and "checks" in D:
        D["checks"] = [dict(c, detail=dict(c["detail"], rows=c["detail"]["rows"][:detail_rows])) for c in D["checks"]]
    return D


def build_dashboard(B, path):
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    data = json.dumps(public_data(B, detail_rows=0), ensure_ascii=False, default=str).replace("</", "<\\/")
    title = f"{B['company']} - Finance dashboard"
    html = html.replace("__FONTS__", _font_css()).replace("__TITLE__", title.replace("<", "")).replace("__DATA__", data)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
