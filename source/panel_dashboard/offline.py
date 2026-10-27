"""Close Panel's remaining resource references for single-file offline export.

Panel INLINE embeds JavaScript, but native stylesheets and icons can still point
at its CDN. Package only assets belonging to the installed, pinned Panel build.
This module neither downloads resources nor bundles arbitrary third-party apps.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import tempfile
from html.parser import HTMLParser
from math import prod
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urljoin, urlsplit

import panel as pn
from bokeh.document import Document
from bokeh.resources import INLINE
from panel.io.embed import embed_state
from panel.io.resources import CDN_DIST, DIST_DIR
from panel.io.save import save
from pyviz_comms import Comm

_PANEL_URL = re.compile(r"https://cdn\.holoviz\.org/panel/[^\s\"'<>\\]+")
_CSS_URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""")


def _check_resource(reference: str) -> None:
    if reference and not reference.startswith(("data:", "#")):
        raise ValueError(
            f"External resource is not supported by offline export: {reference}"
        )


def _model_map(value):
    if isinstance(value, dict) and value.get("type") == "map":
        return dict(value.get("entries", []))
    return value


def _check_plotly_image_source(source) -> None:
    if source and not source.startswith("data:"):
        raise ValueError(
            f"External resource is not supported by offline export: {source}"
        )


def _check_plotly_images(layout) -> None:
    layout = _model_map(layout)
    if not isinstance(layout, dict):
        return
    for image in layout.get("images", []):
        _check_plotly_image_source(_model_map(image).get("source", ""))


def _check_models(value) -> None:
    value = _model_map(value)
    if isinstance(value, dict):
        if value.get("type") == "image":
            _check_plotly_image_source(value.get("source", ""))
        if value.get("name") == "ImportedStyleSheet":
            _check_resource(_model_map(value.get("attributes", {})).get("url", ""))
        if "layout" in value:
            _check_plotly_images(value["layout"])
        if value.get("attr") == "layout":
            _check_plotly_images(value.get("new"))
        # Native finite-state patches store their event JSON as a string.
        if "header" in value and isinstance(value.get("content"), str):
            _check_models(json.loads(value["content"]))
        for child in value.values():
            _check_models(child)
    elif isinstance(value, list):
        for child in value:
            _check_models(child)


class _ResourceAudit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.json_parts: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "script" and attributes.get("type") == "application/json":
            self.json_parts = []
        if tag in {"script", "img", "iframe", "audio", "video", "source", "embed"}:
            _check_resource(attributes.get("src") or "")
        if tag == "link" and set((attributes.get("rel") or "").split()) & {
            "stylesheet",
            "icon",
            "apple-touch-icon",
        }:
            _check_resource(attributes.get("href") or "")

    def handle_data(self, data):
        if self.json_parts is not None:
            self.json_parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.json_parts is not None:
            _check_models(json.loads("".join(self.json_parts)))
            self.json_parts = None


class _PanelAssets:
    def __init__(self):
        self.prefix = str(CDN_DIST)
        self.directory = Path(DIST_DIR)
        self.cache: dict[str, str] = {}

    def uri(self, url: str) -> str:
        if url in self.cache:
            return self.cache[url]
        if not url.startswith(self.prefix):
            raise ValueError(f"Offline export does not support resource: {url}")
        relative = unquote(urlsplit(url).path.split("/dist/", 1)[1])
        parts = PurePosixPath(relative).parts
        if ".." in parts or not parts or relative.startswith("/"):
            raise ValueError(
                "Offline resource path must stay inside Panel's bundled assets"
            )
        path = self.directory.joinpath(*parts)
        if not path.is_file():
            raise ValueError(f"Panel resource is not bundled locally: {relative}")
        payload = path.read_bytes()
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix == ".css":
            css = payload.decode("utf-8")

            def replace(match):
                reference = next(
                    value for value in match.groups() if value is not None
                ).strip()
                if reference.startswith(("data:", "#")):
                    return match.group(0)
                return f'url("{self.uri(urljoin(url, reference))}")'

            css = _CSS_URL.sub(replace, css)
            payload = css.encode("utf-8")
        uri = f"data:{mime};base64,{base64.b64encode(payload).decode('ascii')}"
        self.cache[url] = uri
        return uri


def inline_panel_resources(document: str) -> str:
    """Inline Panel CDN references from its installed distribution, or fail."""
    assets = _PanelAssets()
    result = _PANEL_URL.sub(lambda match: assets.uri(match.group(0)), document)
    audit = _ResourceAudit()
    audit.feed(result)
    audit.close()
    return result


def save_offline(
    view,
    output_path: str | Path,
    *,
    title: str = "Actuarial dashboard",
    max_states: int = 1000,
) -> Path:
    """Export finite native states and bundled assets; budget is per component.

    Renderer-produced views carry independent analytical subtrees. Unregistered
    native views keep the original whole-view Panel export path.
    """
    output = Path(output_path)
    scopes = getattr(view, "_pd_offline_scopes", None)
    if type(max_states) is not int or max_states < 1:
        raise ValueError("Offline state budget must be a positive integer")
    if scopes is not None:
        seen = set()
        for scope in scopes:
            widgets = scope.select(pn.widgets.Select)
            if seen.intersection(widgets):
                raise ValueError(
                    "Shared controls require a deliberate joint state scope"
                )
            seen.update(widgets)
            if any(len(widget.options) > 100 for widget in widgets):
                raise ValueError(
                    "Scope options exceed the supported offline state budget"
                )
            count = prod(len(widget.options) for widget in widgets)
            if count > max_states:
                raise ValueError(
                    f"{scope._pd_analytical_scope}: {count} states exceed state budget {max_states}"
                )
        if set(view.select(pn.widgets.Select)) - seen:
            raise ValueError("Unregistered analytical controls cannot be exported")
    with tempfile.TemporaryDirectory(prefix="panel-export-") as temporary:
        raw = Path(temporary) / "panel.html"
        if scopes is None:
            view.save(
                raw,
                title=title,
                resources=INLINE,
                embed=True,
                embed_json=False,
                max_states=max_states,
                max_opts=100,
                progress=False,
            )
        else:
            document = Document()
            with pn.config.set(embed=True, safe_embed=True):
                root = view.get_root(document, Comm())
                document.add_root(root)
                for scope in scopes:
                    embed_state(
                        scope,
                        root,
                        document,
                        max_states=max_states,
                        max_opts=100,
                        json=False,
                        progress=False,
                    )
            # Saving the prepared Document must not trigger whole-page embedding.
            save(document, str(raw), title=title, resources=INLINE, embed=False)
        document = inline_panel_resources(raw.read_text(encoding="utf-8"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding="utf-8")
    return output
