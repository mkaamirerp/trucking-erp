"""Template rendering for system emails. Blocks are ``{"t": "text", "v": "..."}``, ``{"t": "param", "k": "name"}`` or
``{"t": "link", "k": "param_with_url"}`` (the button). Everything is HTML-escaped; parameters are the only dynamic content.
An EDITED email replaces the subject and body paragraphs with the person's text (``params['__edited__']``)."""
from __future__ import annotations

from html import escape


def _flat(blocks, params: dict) -> str:
    out = []
    for b in blocks or []:
        if b.get("t") == "text":
            out.append(str(b.get("v", "")))
        elif b.get("t") == "param":
            out.append(str(params.get(b.get("k"), "")))
    return "".join(out)


def render_template(subject_blocks, body_blocks, params: dict, button_label: str | None) -> tuple[str, str, str]:
    ed = params.get("__edited__")
    if ed:
        subject, body = str(ed.get("subject", "")), str(ed.get("body", ""))
    else:
        subject, body = _flat(subject_blocks, params), _flat(body_blocks, params)
    subject = " ".join(subject.split())[:200]
    link = params.get("link_url")
    text_body = body + (f"\n\n{button_label or 'Open'}: {link}" if link else "")
    paragraphs = "".join(f"<p>{escape(p)}</p>" for p in body.split("\n\n") if p.strip())
    button = f'<p><a href="{escape(str(link), quote=True)}">{escape(button_label or "Open")}</a></p>' if link else ""
    return subject, text_body, f"<html><body>{paragraphs}{button}</body></html>"
