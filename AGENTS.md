# Agent guide

This repository owns two portable skills and one shared HTML renderer. Edit skills under `.agents/skills/`; `.claude/skills` points to the same source. Keep source attribution and adjacent third-party licenses.

Read CONTRIBUTING.md before changing the renderer. Use synthetic examples and keep private reviews, credentials, and internal links out of source. Preserve compatibility with existing specifications. Do not introduce required personal skills or source-project dependencies.

Run `python3 -m pytest` and the two example rendering commands in README.md. Inspect generated HTML in a browser when changing interactions. Distinguish executed checks from inferred behavior.
