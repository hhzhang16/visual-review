---
name: create-pr-visualizations
description: Creates source-grounded architecture diagrams and interactive visualizations for PRs, MRs, local changes, or architecture topics. Use for standalone explanatory visuals or the PR-wide architecture package consumed by visual-review, without performing a code review.
license: Apache-2.0
metadata:
  author: NVIDIA
  tags:
    - architecture
    - visualization
    - pull-request
---

# Create PR visualizations

<!--
SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: Apache-2.0
-->

Create explanatory visuals from an MR/PR URL, local diff, or architecture topic. This skill explains components and behavior; findings and merge-confidence scores are not required. For a code review, use `visual-review`, which may call this skill for its PR-wide architecture package.

Invoke with ordinary trailing arguments, for example:

- Claude Code: `/create-pr-visualizations explain the changes in <MR URL>`
- Codex: `$create-pr-visualizations explain the changes in <MR URL>`

Resolve the renderer and schema from the sibling installed `visual-review` directory using the relative links below. Both skills are installed together and include their assets. Follow the current target repository's instructions.

## Establish the facts

Read active repository instructions and identify the question the visual must answer. For remote changes, read the current description, base/head revisions, diff, and relevant source. Preserve the author's description unless editing it is explicitly requested. For local changes, establish the base, branch, staged and unstaged diffs, and relevant untracked files. Preserve unrelated work.

Trace the real consumers, canonical owners, and important unchanged dependencies. For an architecture topic without a diff, inspect the relevant implementation and design sources. Separate implemented behavior, proposed changes, and assumptions. Do not infer deployed or tested behavior from a drawing.

Save provenance beside the assets: source URL or local paths, base/head revisions when available, and hashes of the actual diff and source inputs used. Identify uncommitted changes and missing evidence. Use a task-specific artifact directory outside the proposed source changes. Do not include private context in a public-facing diagram.

## Draw the explanation

Prefer an architecture or component map when the question concerns ownership, boundaries, dependencies, or how a system fits together. Choose a sequence diagram for ordering, a state diagram for lifecycle transitions, or a flow diagram for decisions. Avoid turning every architecture map into a left-to-right chain.

- Nest components inside their owning boundaries. Arrange peers, alternatives, external actors, and shared state spatially so placement carries meaning. Include unchanged components needed to explain the change.
- Use a few short, directional curved connectors with concrete labels. Give arrowheads and labels room, avoid crossings through text, and use restrained irregular strokes for a lightly hand-drawn feel when useful.
- Keep labels neutral and factual, such as `Architecture diagram` or `Interactive map`. Do not put a person's name or a personal style name in titles, tabs, legends, or filenames.
- Use readable sans-serif text, deliberate spacing, and a restrained palette. Keep ownership and proposed behavior understandable in grayscale; use labels and line styles rather than color alone. Mark proposals explicitly.
- Keep detail in surrounding prose or interactive context. Do not add decorative nodes, invented measurements, or unsupported relationships.

Author an editable, static SVG with a positive `viewBox`, meaningful `title` and `desc`, and short alt text. Export a PNG preview of the same drawing. Keep fonts available in the rendering environment, and avoid scripts, external assets, or active SVG elements. When embedding into the shared renderer, follow its current SVG/PNG limits and supported static elements.

Inspect the rendered SVG/PNG at full size, normal embedded width, and in grayscale. Fix clipping, small text, ambiguous boundaries, and awkward connectors. If rendering or visual inspection is unavailable, retain the editable source and state which checks remain; do not claim an inspected preview.

## Add interaction through the shared renderer

Read the installed [visual-review schema](../visual-review/references/review-schema.md) and check the available [renderer](../visual-review/scripts/render_review.py) before constructing a spec. Reuse that renderer and its self-contained assets rather than adding another HTML renderer.

When the installed renderer supports `mode: "visualizations"`, use that mode with the fields its schema requires. It produces an explanatory page without findings or review scores. Use the same facts for the interactive component map and the authored artwork; the authored spatial map complements graph interactions rather than replacing them. Attach assets through the supported schema fields and keep their standalone files.

```bash
python3 <visual-review-dir>/scripts/render_review.py \
  --spec <artifact-dir>/visualization.json \
  --output <artifact-dir>/visualization.html
```

Supply `--diff <artifact-dir>/change.diff` when a diff is available and useful. The standalone mode does not require a diff. Use only real source links or registered targets; omit evidence links that cannot resolve without a diff.

If the installed renderer does not support visualization mode, deliver SVG/PNG and explain that interactive output is unavailable in that version. Do not fabricate review findings, scores, or a fake review spec to satisfy its review-mode validation. Do not build a second renderer as a workaround.

Inspect the HTML when a browser is available, including map controls, keyboard navigation, artwork, and downloads. Confirm the page opens without runtime network dependencies. Distinguish successful generation from browser behavior actually tested.

## Return the package

Deliver the editable SVG, PNG preview, alt text, provenance, and any supported interactive HTML/spec, with the checks performed and remaining limitations. A short explanation must remain understandable without interaction. Local HTML is an artifact, not a hosted link for remote reviewers.

When invoked by `visual-review`, return the PR-wide diagram package to that caller for inclusion in its existing spec. Do not launch another review or call `visual-review` recursively. Finding-specific review content stays with the caller. When asked for an MR description too, reuse the completed diagram package with `prepare-pr-description` if that skill is installed. Otherwise draft the description from the target repository's template and actual evidence, with a human-readable overview and the completed diagram. Preserve its checklist and never invent validation results.

Creating a package does not authorize repository edits, staging, commits, pushes, MR updates, uploads, or other publication. Keep assets local unless the user separately authorizes a permitted publication action.
