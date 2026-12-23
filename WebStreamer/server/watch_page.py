"""HTML player page with "open in app" buttons."""

import html
import mimetypes
from urllib.parse import quote

_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
body{{margin:0;padding:16px;background:#0f0f12;color:#eee;font-family:system-ui,sans-serif}}
main{{max-width:860px;margin:auto}}
h1{{font-size:1rem;word-break:break-all}}
video,audio{{width:100%;background:#000;border-radius:10px}}
.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-top:14px}}
a,button{{display:block;padding:13px;border:0;border-radius:10px;background:#26262d;color:#fff;
text-align:center;text-decoration:none;font:inherit;cursor:pointer}}
.p{{background:#e50914}}
small{{color:#999}}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
<{tag} src="{url}" controls playsinline preload="metadata"></{tag}>
<p><small>No picture or sound? Browser can't play this format. Open it in an app below.</small></p>
<div class="g">
<a class="p" href="{url}" download>Download</a>
<a class="android" href="{vlc}">VLC</a>
<a class="android" href="{mx}">MX Player</a>
<a class="android" href="{mxpro}">MX Player Pro</a>
<a class="android" href="{any}">Other app</a>
<a class="ios" href="{vlc_ios}">VLC (iOS)</a>
<button id="copy" data-url="{url}">Copy link</button>
</div>
</main>
<script>
var ua = navigator.userAgent;
function hide(c) {{ document.querySelectorAll(c).forEach(function (e) {{ e.style.display = "none"; }}); }}
if (!/Android/i.test(ua)) hide(".android");
if (!/iPhone|iPad|iPod/i.test(ua)) hide(".ios");
document.getElementById("copy").onclick = function () {{
  var b = this;
  if (!navigator.clipboard) {{ prompt("Copy link", b.dataset.url); return; }}
  navigator.clipboard.writeText(b.dataset.url).then(function () {{ b.textContent = "Copied"; }});
}};
</script>
</body>
</html>
"""


def _intent(url: str, title: str, kind: str, package: str = "") -> str:
    scheme, _, rest = url.partition("://")
    pkg = f"package={package};" if package else ""
    return (
        f"intent://{rest}#Intent;scheme={scheme};action=android.intent.action.VIEW;"
        f"type={kind}/*;{pkg}S.title={quote(title, safe='')};end"
    )


def render_watch_page(name: str, url: str, mime_type: str) -> str:
    mime = mime_type or mimetypes.guess_type(name)[0] or ""
    kind = "audio" if mime.startswith("audio/") else "video"
    values = {
        "title": name,
        "url": url,
        "vlc": _intent(url, name, kind, "org.videolan.vlc"),
        "mx": _intent(url, name, kind, "com.mxtech.videoplayer.ad"),
        "mxpro": _intent(url, name, kind, "com.mxtech.videoplayer.pro"),
        "any": _intent(url, name, kind),
        "vlc_ios": "vlc-x-callback://x-callback-url/stream?url=" + quote(url, safe=""),
    }
    return _PAGE.format(tag=kind, **{k: html.escape(v) for k, v in values.items()})
