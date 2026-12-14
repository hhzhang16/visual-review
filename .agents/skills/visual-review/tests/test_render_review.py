# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import copy
import base64
import hashlib
import importlib.util
import json
import sys
import struct
import zlib
from pathlib import Path

import pytest

SKILL_ROOT = Path(__file__).parents[1]
RENDERER_PATH = SKILL_ROOT / "scripts/render_review.py"
TEMPLATE_PATH = SKILL_ROOT / "assets/review-template.html"

module_spec = importlib.util.spec_from_file_location(
    "visual_review_renderer", RENDERER_PATH
)
if module_spec is None or module_spec.loader is None:
    raise RuntimeError(f"Unable to load {RENDERER_PATH}")
renderer = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(renderer)


def base_spec():
    return {
        "title": "Review",
        "correctness_score": {
            "base": 5,
            "value": 5,
            "summary": "No correctness change.",
            "factors": [],
        },
        "risk_score": {
            "base": 10,
            "value": 10,
            "summary": "Safe to merge.",
            "factors": [],
        },
        "findings": [
            {
                "id": "finding-one",
                "severity": "P2",
                "title": "Finding",
                "summary": "A focused finding.",
                "details": [
                    {"label": "Trigger", "items": ["The trigger occurs."]},
                    {"label": "Impact", "items": ["The impact follows."]},
                ],
                "suggested_fix": {
                    "summary": "Fix the behavior.",
                    "steps": ["Apply the focused fix."],
                    "tests": [],
                },
                "agent_prompt": "Fix the focused behavior.",
                "file": "example.py",
                "side": "new",
                "line": 1,
                "involves_api_objects": False,
            }
        ],
        "diagrams": [
            {
                "id": "diagram-information-flow",
                "type": "component",
                "primary": True,
                "finding_ids": [],
                "title": "Information flow",
                "nodes": [
                    {
                        "id": "caller",
                        "label": "Caller",
                        "kind": "changed",
                        "target": "finding-one",
                    },
                    {"id": "callee", "label": "Callee", "kind": "existing"},
                ],
                "edges": [
                    {
                        "from": "caller",
                        "to": "callee",
                        "label": "Call",
                        "target": "finding-one",
                    }
                ],
            }
        ],
    }


def text_diff():
    return renderer.parse_diff(
        "diff --git a/example.py b/example.py\n"
        "--- a/example.py\n"
        "+++ b/example.py\n"
        "@@ -0,0 +1 @@\n"
        "+new_call()\n"
    )


def artwork_png(width=1, height=1):
    def chunk(kind, data):
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff\xff"))
        + chunk(b"IEND", b"")
    )


def hannah_artwork():
    return {
        "svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">\n'
        "<title>Request flow</title><desc>Caller sends work to the gateway.</desc>"
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10Z"/></marker></defs>'
        '<rect x="10" y="10" width="100" height="60" rx="8" style="fill:#fff;stroke:#112233"/>'
        '<path d="M110 40L200 40" marker-end="url(#arrow)"/>'
        '<text x="20" y="40" font-family="Arial, sans-serif">Caller &amp; gateway</text></svg>',
        "png_base64": base64.b64encode(artwork_png()).decode("ascii"),
        "alt": "A caller sends work to the batch gateway.",
        "caption": "Request flow through the gateway.",
    }


def test_hannah_artwork_preserves_assets_and_does_not_mutate_spec():
    spec = base_spec()
    art = hannah_artwork()
    spec["diagrams"][0]["hannah_style"] = art
    original = copy.deepcopy(spec)
    normalized = renderer.validate_spec(spec, text_diff())
    actual = normalized["diagrams"][0]["hannah_style"]
    assert base64.b64decode(actual["svg_base64"]) == art["svg"].encode("utf-8")
    assert actual["svg"] == art["svg"]
    assert actual["png_base64"] == art["png_base64"]
    assert base64.b64decode(actual["png_base64"]) == artwork_png()
    assert actual["alt"] == art["alt"]
    assert actual["caption"] == art["caption"]
    assert spec == original


def test_hannah_artwork_is_optional():
    spec = base_spec()
    normalized = renderer.validate_spec(spec, text_diff())
    assert "hannah_style" not in normalized["diagrams"][0]
    art = hannah_artwork()
    del art["caption"]
    spec["diagrams"][0]["hannah_style"] = art
    assert (
        "caption"
        not in renderer.validate_spec(spec, text_diff())["diagrams"][0]["hannah_style"]
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("svg", None),
        ("svg", ""),
        ("png_base64", " "),
        ("alt", ""),
        ("alt", None),
        ("caption", " "),
        ("caption", 1),
        ("png_base64", "data:image/png;base64,AAAA"),
        ("png_base64", "!!!!"),
        ("png_base64", "aGVsbG8="),
    ],
)
def test_hannah_artwork_rejects_invalid_fields(field, value):
    spec = base_spec()
    art = hannah_artwork()
    art[field] = value
    spec["diagrams"][0]["hannah_style"] = art
    with pytest.raises(renderer.ReviewError, match="hannah_style"):
        renderer.validate_spec(spec, text_diff())


@pytest.mark.parametrize("value", [None, "art.svg", []])
def test_hannah_artwork_requires_object(value):
    spec = base_spec()
    spec["diagrams"][0]["hannah_style"] = value
    with pytest.raises(renderer.ReviewError, match="hannah_style"):
        renderer.validate_spec(spec, text_diff())


@pytest.mark.parametrize(
    "payload",
    [
        "<script>alert(1)</script>",
        "<foreignObject><div>unsafe</div></foreignObject>",
        '<image href="https://example.com/image.png"/>',
        '<image href="data:image/png;base64,AAAA"/>',
        '<use href="#arrow"/>',
        '<a href="javascript:alert(1)"><text>Link</text></a>',
        '<rect onclick="alert(1)"/>',
        '<rect onload="alert(1)"/>',
        '<rect fill="url(https://example.com/paint.svg)"/>',
        '<rect fill="url(data:image/svg+xml;base64,AAAA)"/>',
        '<rect style="fill:url(//example.com/a)"/>',
        '<rect style="fill:u\\72l(https://example.com/a)"/>',
        '<rect style="fill:u/**/rl(https://example.com/a)"/>',
        '<rect style="@import:https://example.com/a"/>',
        '<rect style="background:url(https://example.com/a)"/>',
        '<rect style="filter:url(#arrow)"/>',
        '<style>@import url("https://example.com/a");</style>',
        '<animate attributeName="x" from="0" to="100"/>',
        '<path marker-end="url(#missing)"/>',
        '<rect xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="https://example.com/a"/>',
        '<rect xmlns="http://www.w3.org/1999/xhtml"/>',
        '<g id="arrow"/>',
    ],
)
def test_hannah_svg_rejects_active_or_resource_content(payload):
    spec = base_spec()
    art = hannah_artwork()
    art["svg"] = art["svg"].replace("</svg>", payload + "</svg>")
    spec["diagrams"][0]["hannah_style"] = art
    with pytest.raises(renderer.ReviewError, match="hannah_style.svg"):
        renderer.validate_spec(spec, text_diff())


@pytest.mark.parametrize(
    "transform",
    [
        lambda svg: '<!DOCTYPE svg [<!ENTITY name "expanded">]>' + svg,
        lambda svg: '<!DOCTYPE svg SYSTEM "https://example.com/external.dtd">' + svg,
        lambda svg: '<?xml-stylesheet href="https://example.com/style.css"?>' + svg,
        lambda svg: svg.replace("</svg>", "&unknown;</svg>"),
        lambda svg: svg.replace('viewBox="0 0 400 200"', 'viewBox="0 0 0 200"'),
        lambda svg: svg.replace('viewBox="0 0 400 200"', 'viewBox="0 0 inf 200"'),
        lambda svg: svg.replace('viewBox="0 0 400 200"', 'viewBox="0 0 400"'),
        lambda svg: svg.replace("<title>Request flow</title>", ""),
        lambda svg: svg.replace(
            "<desc>Caller sends work to the gateway.</desc>", "<desc> </desc>"
        ),
        lambda svg: svg.replace("</svg>", ""),
        lambda svg: svg.replace('xmlns="http://www.w3.org/2000/svg"', ""),
        lambda svg: svg.replace("</svg>", "\ud800</svg>"),
        lambda svg: svg.replace(
            "</svg>", "x" * renderer.MAX_HANNAH_SVG_BYTES + "</svg>"
        ),
    ],
)
def test_hannah_svg_rejects_invalid_xml_metadata_and_size(transform):
    spec = base_spec()
    art = hannah_artwork()
    art["svg"] = transform(art["svg"])
    spec["diagrams"][0]["hannah_style"] = art
    with pytest.raises(renderer.ReviewError, match="hannah_style.svg"):
        renderer.validate_spec(spec, text_diff())


def test_hannah_svg_accepts_text_that_mentions_urls_and_escaped_markup():
    spec = base_spec()
    art = hannah_artwork()
    art["svg"] = art["svg"].replace(
        "Caller &amp; gateway", "https://example.com/API &amp; &lt;script&gt; → caller"
    )
    spec["diagrams"][0]["hannah_style"] = art
    assert (
        renderer.validate_spec(spec, text_diff())["diagrams"][0]["hannah_style"]["svg"]
        == art["svg"]
    )


@pytest.mark.parametrize(
    "png",
    [
        b"\x89PNG\r\n\x1a\n",
        artwork_png()[:24],
        artwork_png()[:-12],
        artwork_png() + b"trailing",
        artwork_png(0, 1),
        artwork_png(1, 20000),
        artwork_png(10000, 10000),
        artwork_png()[:-1] + b"!",
    ],
)
def test_hannah_png_rejects_truncation_corruption_and_dimensions(png):
    spec = base_spec()
    art = hannah_artwork()
    art["png_base64"] = base64.b64encode(png).decode("ascii")
    spec["diagrams"][0]["hannah_style"] = art
    with pytest.raises(renderer.ReviewError, match="hannah_style.png_base64"):
        renderer.validate_spec(spec, text_diff())


def test_hannah_png_rejects_oversized_input():
    spec = base_spec()
    art = hannah_artwork()
    art["png_base64"] = base64.b64encode(
        b"x" * (renderer.MAX_HANNAH_PNG_BYTES + 1)
    ).decode("ascii")
    spec["diagrams"][0]["hannah_style"] = art
    with pytest.raises(renderer.ReviewError, match="exceeds 8 MiB"):
        renderer.validate_spec(spec, text_diff())


def test_hannah_artwork_is_restricted_to_primary_component_diagram():
    spec = base_spec()
    extra = copy.deepcopy(spec["diagrams"][0])
    extra.update(
        id="finding-diagram",
        primary=False,
        finding_ids=["finding-one"],
        hannah_style=hannah_artwork(),
    )
    spec["diagrams"].append(extra)
    with pytest.raises(renderer.ReviewError, match="only on the primary component"):
        renderer.validate_spec(spec, text_diff())


@pytest.mark.parametrize(
    "reserved",
    [
        "architecture-tabs",
        "architecture-map-tab",
        "architecture-hannah-tab",
        "architecture-map-panel",
        "architecture-hannah-panel",
        "architecture-hannah-image",
        "architecture-hannah-caption",
        "architecture-svg-download",
        "architecture-png-download",
    ],
)
def test_architecture_ids_cannot_be_reused_by_findings(reserved):
    spec = base_spec()
    spec["findings"][0]["id"] = reserved
    with pytest.raises(renderer.ReviewError, match=reserved):
        renderer.validate_spec(spec, text_diff())


def test_description_preserves_repository_markdown():
    spec = base_spec()
    description = {
        "title": "docs(batch): explain tuning",
        "markdown": "### Why\n\nKeep `asyncConcurrency` unchanged.\n\n- [ ] Hosted CI\n",
        "repository": "ai-dynamo/dynamo",
        "template_path": ".github/pull_request_template.md",
    }
    spec["mr_description"] = description
    normalized = renderer.validate_spec(spec, text_diff())
    assert normalized["mr_description"] == description


@pytest.mark.parametrize(
    "description",
    [
        [],
        "description",
        {},
        {"title": "Title", "markdown": " "},
        {"title": False, "markdown": "Body"},
        {"title": "Title", "markdown": "Body", "template_path": 12},
    ],
)
def test_description_rejects_unusable_input(description):
    spec = base_spec()
    spec["mr_description"] = description
    with pytest.raises(renderer.ReviewError, match="mr_description"):
        renderer.validate_spec(spec, text_diff())


@pytest.mark.parametrize(
    "reserved", ["description-preview", "review-panel", "mr-description-panel"]
)
def test_description_ids_cannot_be_reused_by_findings(reserved):
    spec = base_spec()
    spec["findings"][0]["id"] = reserved
    with pytest.raises(renderer.ReviewError, match=reserved):
        renderer.validate_spec(spec, text_diff())


def render_review(tmp_path, monkeypatch, spec, diff):
    spec_path = tmp_path / "review.json"
    diff_path = tmp_path / "review.diff"
    output_path = tmp_path / "review.html"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    diff_path.write_text(diff, encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(RENDERER_PATH),
            "--spec",
            str(spec_path),
            "--diff",
            str(diff_path),
            "--output",
            str(output_path),
        ],
    )

    assert renderer.main() == 0
    return output_path.read_text(encoding="utf-8")


def test_render_embeds_authored_artwork_and_preserves_description(
    tmp_path, monkeypatch
):
    spec = base_spec()
    art = hannah_artwork()
    art["svg_base64"] = "untrusted-derived-value"
    spec["diagrams"][0]["hannah_style"] = art
    spec["mr_description"] = {
        "title": "Review title",
        "markdown": "### Why\n\nOriginal text.\n",
    }
    html = render_review(
        tmp_path,
        monkeypatch,
        spec,
        "diff --git a/example.py b/example.py\n@@ -0,0 +1 @@\n+new_call()\n",
    )
    payload, _ = json.JSONDecoder().raw_decode(html.split("const DATA=", 1)[1])
    embedded = payload["diagrams"][0]["hannah_style"]
    assert base64.b64decode(embedded["svg_base64"]) == art["svg"].encode("utf-8")
    assert embedded["png_base64"] == art["png_base64"]
    assert payload["mr_description"] == spec["mr_description"]
    assert 'download="architecture.svg"' in html
    assert 'download="architecture.png"' in html
    assert "image.src=svgUrl;image.alt=hannahStyle.alt" in html
    assert "caption.textContent=hannahStyle.caption" in html
    assert "untrusted-derived-value" not in html


def test_render_without_artwork_keeps_interactive_map_and_description(
    tmp_path, monkeypatch
):
    spec = base_spec()
    spec["mr_description"] = {
        "title": "Review title",
        "markdown": "Unchanged description.",
    }
    html = render_review(
        tmp_path,
        monkeypatch,
        spec,
        "diff --git a/example.py b/example.py\n@@ -0,0 +1 @@\n+new_call()\n",
    )
    payload, _ = json.JSONDecoder().raw_decode(html.split("const DATA=", 1)[1])
    assert "hannah_style" not in payload["diagrams"][0]
    assert payload["mr_description"] == spec["mr_description"]
    assert (
        'id="architecture-tabs" role="tablist" aria-label="Architecture views" hidden'
        in html
    )
    assert (
        'id="architecture-hannah-panel" role="tabpanel" aria-labelledby="architecture-hannah-tab" hidden'
        in html
    )
    assert (
        'id="architecture-map-tab" type="button" role="tab" aria-controls="architecture-map-panel" aria-selected="true"'
        in html
    )


def test_parse_diff_handles_metadata_and_binary_payloads():
    parsed = renderer.parse_diff(
        "diff --git a/mode.sh b/mode.sh\n"
        "old mode 100644\n"
        "new mode 100755\n"
        "diff --git a/image.png b/image.png\n"
        "new file mode 100644\n"
        "index 0000000..1111111\n"
        "Binary files /dev/null and b/image.png differ\n"
        "diff --git a/data.bin b/data.bin\n"
        "new file mode 100644\n"
        "index 0000000..2222222\n"
        "GIT binary patch\n"
        "literal 3\n"
        "KcmZQzWZ\n"
        "diff --git a/source.py b/copy.py\n"
        "similarity index 100%\n"
        "copy from source.py\n"
        "copy to copy.py\n"
        "diff --git a/example.py b/example.py\n"
        "--- a/example.py\n"
        "+++ b/example.py\n"
        "@@ -0,0 +1 @@\n"
        "+new_call()\n"
    )

    assert [item["path"] for item in parsed["files"]] == [
        "mode.sh",
        "image.png",
        "data.bin",
        "copy.py",
        "example.py",
    ]
    assert parsed["additions"] == 1
    assert parsed["deletions"] == 0
    assert ("example.py", "new", 1) in parsed["line_keys"]


def test_parse_diff_treats_header_like_changed_lines_as_hunk_content():
    parsed = renderer.parse_diff(
        "diff --git a/example.py b/example.py\n"
        "--- a/example.py\n"
        "+++ b/example.py\n"
        "@@ -10,2 +10,2 @@\n"
        "--- removed marker\n"
        "+++ added marker\n"
        " unchanged\n"
    )

    rows = [row for row in parsed["files"][0]["rows"] if row["type"] != "meta"]
    assert [row["type"] for row in rows] == ["hunk", "del", "add", "context"]
    assert [row["text"] for row in rows[1:]] == [
        "-- removed marker",
        "++ added marker",
        "unchanged",
    ]
    assert parsed["additions"] == 1
    assert parsed["deletions"] == 1
    assert parsed["line_positions"][("example.py", "old", 10)] == (10, 10)
    assert parsed["line_positions"][("example.py", "new", 10)] == (11, 10)
    assert ("example.py", "old", 11) in parsed["line_keys"]
    assert ("example.py", "new", 11) in parsed["line_keys"]
    file_hash = hashlib.sha1(b"example.py").hexdigest()
    anchors = renderer.gitlab_line_anchors(
        "https://gitlab.example.com/group/project/-/merge_requests/42", parsed
    )["example.py"]
    assert anchors["old:10"].endswith(f"#{file_hash}_10_10")
    assert anchors["new:10"].endswith(f"#{file_hash}_11_10")


def test_validate_spec_derives_gitlab_file_and_line_links():
    spec = base_spec()
    spec["source_url"] = "https://gitlab.example.com/group/project/-/merge_requests/42"

    normalized = renderer.validate_spec(spec, text_diff())
    file_hash = hashlib.sha1(b"example.py").hexdigest()
    diffs_url = "https://gitlab.example.com/group/project/-/merge_requests/42/diffs"

    assert normalized["derived"]["source_provider"] == "gitlab"
    assert normalized["derived"]["source_files_url"] == diffs_url
    assert normalized["derived"]["source_diff_anchors"]["example.py"] == (
        f"{diffs_url}?pin={file_hash}#{file_hash}"
    )
    assert normalized["derived"]["source_line_anchors"]["example.py"]["new:1"] == (
        f"{diffs_url}?pin={file_hash}#{file_hash}_0_1"
    )


def test_render_allows_placeholder_tokens_in_review_content(tmp_path, monkeypatch):
    tokens = "__REVIEW_DATA_JSON__ __CYTOSCAPE_JS__ __DAGRE_JS__ __CYTOSCAPE_DAGRE_JS__"
    rendered = render_review(
        tmp_path,
        monkeypatch,
        base_spec(),
        "diff --git a/example.py b/example.py\n"
        "--- a/example.py\n"
        "+++ b/example.py\n"
        "@@ -0,0 +1 @@\n"
        f"+{tokens}\n",
    )

    assert f'"text":"{tokens}"' in rendered


def test_render_escapes_script_closers_in_review_content(tmp_path, monkeypatch):
    closer = "</script>"
    escaped_closer = r"<\/script>"
    spec = base_spec()
    spec["findings"][0]["summary"] = f"Review content {closer} remains inert."

    rendered = render_review(
        tmp_path,
        monkeypatch,
        spec,
        "diff --git a/example.py b/example.py\n"
        "--- a/example.py\n"
        "+++ b/example.py\n"
        "@@ -0,0 +1 @@\n"
        "+new_call()\n",
    )

    assert f'"summary":"Review content {escaped_closer} remains inert."' in rendered
    assert rendered.count(closer) == TEMPLATE_PATH.read_text(encoding="utf-8").count(
        closer
    )


def test_validate_spec_rejects_boolean_line_numbers():
    finding_spec = base_spec()
    finding_spec["findings"][0]["line"] = True

    file_spec = base_spec()
    file_spec["file_map"] = [{"path": "example.py", "total_lines": True, "markers": []}]

    marker_spec = base_spec()
    marker_spec["file_map"] = [
        {
            "path": "example.py",
            "total_lines": 1,
            "markers": [
                {
                    "line": True,
                    "target": "finding-one",
                    "kind": "risk",
                }
            ],
        }
    ]

    matrix_spec = base_spec()
    matrix_spec["test_matrix"] = [
        {
            "finding_ids": ["finding-one"],
            "case": "Boolean line",
            "expected": "Rejected",
            "status": "missing",
            "file": "example.py",
            "side": "new",
            "line": True,
        }
    ]

    invalid_specs = [
        (finding_spec, r"findings\[0\]\.line"),
        (file_spec, r"file_map\[0\]\.total_lines"),
        (marker_spec, r"file_map\[0\]\.markers\[0\]\.line"),
        (matrix_spec, r"test_matrix\[0\]\.line"),
    ]
    for spec, error in invalid_specs:
        with pytest.raises(renderer.ReviewError, match=error):
            renderer.validate_spec(copy.deepcopy(spec), text_diff())


def test_component_targets_have_keyboard_links():
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    assert "function parseDiff" not in template
    assert "const files=arr(DATA.derived.files);" in template
    assert 'class="component-links"' in template
    assert '<a href="#${esc(link.target)}">' in template
    assert 'aria-describedby="${linksId}"' in template
    assert "componentTargets(diagram)" in template


def visualization_spec():
    spec = base_spec()
    spec["mode"] = "visualizations"
    for field in ("correctness_score", "risk_score", "findings"):
        spec.pop(field)
    for node in spec["diagrams"][0]["nodes"]:
        node.pop("target", None)
    for edge in spec["diagrams"][0]["edges"]:
        edge.pop("target", None)
    return spec


def test_visualizations_need_no_diff_or_review_assessments():
    spec = visualization_spec()
    original = copy.deepcopy(spec)
    normalized = renderer.validate_spec(spec)
    assert normalized["mode"] == "visualizations"
    assert normalized["derived"]["files"] == []
    assert normalized["findings"] == []
    assert "correctness_score" not in normalized
    assert "risk_score" not in normalized
    assert "status" not in normalized
    assert spec == original


@pytest.mark.parametrize(
    "field", ["correctness_score", "risk_score", "status", "findings", "code_blocks"]
)
def test_visualizations_reject_review_assessments(field):
    spec = visualization_spec()
    spec[field] = base_spec().get(field, "Review claim")
    with pytest.raises(renderer.ReviewError, match=field):
        renderer.validate_spec(spec)


def test_review_still_requires_diff_and_scores():
    with pytest.raises(renderer.ReviewError, match="requires a unified diff"):
        renderer.validate_spec(base_spec())
    spec = base_spec()
    spec.pop("risk_score")
    with pytest.raises(renderer.ReviewError, match="risk_score"):
        renderer.validate_spec(spec, text_diff())


def test_visualizations_still_validate_graph_targets():
    spec = visualization_spec()
    spec["diagrams"][0]["nodes"][0]["target"] = "missing"
    with pytest.raises(renderer.ReviewError, match="unknown id"):
        renderer.validate_spec(spec)


def test_unknown_mode_is_rejected():
    spec = base_spec()
    spec["mode"] = "preview"
    with pytest.raises(renderer.ReviewError, match="mode must be"):
        renderer.validate_spec(spec, text_diff())


def test_visualizations_cli_renders_without_diff(tmp_path, monkeypatch):
    spec_path = tmp_path / "visualizations.json"
    output_path = tmp_path / "visualizations.html"
    spec_path.write_text(json.dumps(visualization_spec()), encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        [str(RENDERER_PATH), "--spec", str(spec_path), "--output", str(output_path)],
    )
    assert renderer.main() == 0
    html = output_path.read_text(encoding="utf-8")
    assert '"mode":"visualizations"' in html
    assert '"correctness_score":' not in html
    assert '"risk_score":' not in html
    assert "if(!standalone)renderDiffView()" in html


def test_review_cli_rejects_missing_diff(tmp_path, monkeypatch, capsys):
    spec_path = tmp_path / "review.json"
    spec_path.write_text(json.dumps(base_spec()), encoding="utf-8")
    monkeypatch.setattr(
        sys, "argv", [str(RENDERER_PATH), "--spec", str(spec_path), "--validate-only"]
    )
    assert renderer.main() != 0
    assert "requires a unified diff" in capsys.readouterr().err


def test_visualizations_accept_sequence_without_review_associations():
    spec = visualization_spec()
    spec["diagrams"].append(
        {
            "id": "request-sequence",
            "type": "sequence",
            "title": "Request lifecycle",
            "participants": ["Caller", "Worker"],
            "events": [{"from": "Caller", "to": "Worker", "label": "Request"}],
        }
    )
    normalized = renderer.validate_spec(spec)
    assert len(normalized["diagrams"]) == 2
    spec["diagrams"][1]["events"][0]["to"] = "Unknown"
    with pytest.raises(renderer.ReviewError, match="unknown participant"):
        renderer.validate_spec(spec)


def test_visualizations_preserve_artwork_security_checks():
    spec = visualization_spec()
    spec["diagrams"][0]["hannah_style"] = hannah_artwork()
    assert renderer.validate_spec(spec)["diagrams"][0]["hannah_style"]["svg_base64"]
    spec["diagrams"][0]["hannah_style"]["svg"] = (
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    )
    with pytest.raises(renderer.ReviewError):
        renderer.validate_spec(spec)


@pytest.mark.parametrize(
    "target",
    [
        "line-example-py-new-1",
        "findings-overview",
        "diff-root",
        "file-map",
        "test-matrix",
        "architecture-hannah-panel",
        "caller",
    ],
)
@pytest.mark.parametrize("location", ["node", "edge", "sequence"])
def test_visualization_links_reject_unrendered_targets(target, location):
    spec = visualization_spec()
    if location == "node":
        spec["diagrams"][0]["nodes"][0]["target"] = target
    elif location == "edge":
        spec["diagrams"][0]["edges"][0]["target"] = target
    else:
        spec["diagrams"].append(
            {
                "id": "request-sequence",
                "type": "sequence",
                "title": "Request lifecycle",
                "participants": ["Caller", "Worker"],
                "events": [
                    {
                        "from": "Caller",
                        "to": "Worker",
                        "label": "Request",
                        "target": target,
                    }
                ],
            }
        )
    with pytest.raises(renderer.ReviewError, match="unknown id"):
        renderer.validate_spec(spec, text_diff())


@pytest.mark.parametrize(
    "target",
    [
        "diagrams",
        "diagram-information-flow",
        "review-summary",
        "scope-visual-review",
        "graph-diagram-information-flow",
    ],
)
def test_visualization_links_accept_visible_targets(target):
    spec = visualization_spec()
    spec["diagrams"][0]["nodes"][0]["target"] = target
    spec["diagrams"][0]["edges"][0]["target"] = target
    renderer.validate_spec(spec)


def test_visualizations_reserve_hidden_and_generated_ids():
    for reserved in ("findings-overview", "graph-diagram-information-flow"):
        spec = visualization_spec()
        spec["diagrams"].append(
            {
                "id": reserved,
                "type": "sequence",
                "title": "Request lifecycle",
                "participants": ["Caller", "Worker"],
                "events": [{"from": "Caller", "to": "Worker", "label": "Request"}],
            }
        )
        with pytest.raises(renderer.ReviewError, match="duplicate"):
            renderer.validate_spec(spec)


@pytest.mark.parametrize(
    "field,value", [("nodes", None), ("edges", None), ("nodes", 3), ("edges", "wrong")]
)
def test_visualizations_reject_malformed_graph_collections(field, value):
    spec = visualization_spec()
    spec["diagrams"][0][field] = value
    with pytest.raises(renderer.ReviewError, match=field):
        renderer.validate_spec(spec)


@pytest.mark.parametrize("commands", ["", " ", [], {}, False, 42, None])
def test_git_commands_rejects_unusable_input(commands):
    spec = base_spec()
    spec["git_commands"] = commands
    with pytest.raises(renderer.ReviewError, match="git_commands"):
        renderer.validate_spec(spec, text_diff())


def test_git_commands_preserves_literal_shell_and_html(tmp_path, monkeypatch):
    spec = base_spec()
    commands = "git add -- 'src/odd file.py'\ngit commit -s -m 'fix: preserve </script> and $(text)'\n"
    spec["git_commands"] = commands
    html = render_review(tmp_path, monkeypatch, spec, "diff --git a/example.py b/example.py\n@@ -0,0 +1 @@\n+new_call()\n")
    payload, _ = json.JSONDecoder().raw_decode(html.split("const DATA=", 1)[1])
    assert payload["git_commands"] == commands
    assert commands not in html
    assert 'href="#findings-overview">Findings</a>' not in html
    assert 'id="source-link"' in html


@pytest.mark.parametrize("reserved", ["git-handoff", "git-commands-text", "copy-git-commands", "git-copy-status"])
def test_git_command_ids_cannot_be_reused(reserved):
    spec = base_spec()
    spec["findings"][0]["id"] = reserved
    with pytest.raises(renderer.ReviewError, match=reserved):
        renderer.validate_spec(spec, text_diff())


def test_visualization_rejects_git_commands():
    spec = visualization_spec()
    spec["git_commands"] = "git status --short"
    with pytest.raises(renderer.ReviewError, match="git_commands is not supported"):
        renderer.validate_spec(spec)
