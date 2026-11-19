# Contributing

Keep changes focused on the skills, their shared renderer, and examples that exercise them. Explain the behavior you changed and provide the checks you ran. Keep private source, credentials, internal links, and generated review content out of contributions.

## Development

Use Python 3.10 or newer. The renderer needs only the standard library. Install `pytest` in your development environment, then run the tests from the repository root:

```bash
python3 -m pytest
```

Run both example commands in the README when changing the renderer or template. For interactive changes, open the generated HTML and check navigation, diagram controls, keyboard behavior, downloads, and any copy controls affected by the change. Report checks that could not be run instead of treating generation as browser validation.

## Design boundaries

Keep one renderer for review and standalone visualization pages. Review mode must retain its findings, score, diff-anchor, and evidence validation. Standalone visualization mode must work without invented findings or scores. Keep optional fields compatible with existing specifications, and update the schema and examples when the input contract changes.

Keep generated HTML self-contained. Do not add a runtime backend service or introduce changes to inference or serving systems. New dependencies need a concrete consumer and a reason the existing implementation cannot meet that need.

Skill instructions live in `.agents/skills/`; edit those canonical files rather than creating another copy under `.claude/skills`. Preserve source attribution, copyright notices, and vendored licenses. Reuse existing assets and helpers before adding another implementation.

Tests should cover observable behavior and failure cases, including malformed inputs and legacy specifications. Use synthetic fixtures rather than real private reviews. When changing browser behavior, supplement renderer tests with a browser check of the actual output.
