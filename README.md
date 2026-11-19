# Visual review

Agent skills for explaining code changes with interactive diagrams and reviewing them in a portable HTML page.

- **`visual-review`** reviews a GitHub or GitLab pull request, local changes, or a supplied diff. Its HTML page brings together findings, supporting evidence, an annotated code diff, and architecture diagrams.
- **`create-pr-visualizations`** creates standalone architecture maps and explanations. Use it for nested component boundaries, request flows, or sequence diagrams without producing review findings or scores.

The generated HTML contains its scripts and assets and opens offline in a browser. Creating a page does not upload it or publish anything to a pull request. Review conclusions come from the agent and its evidence; the renderer validates the specification and builds the page.

Example screenshot: <img width="1641" height="905" alt="image" src="https://github.com/user-attachments/assets/b1891907-9c96-4985-8199-c8ff55484844" />


## Install the skills

Use Python 3.10 or newer. From this checkout, install both skills for your agent:

```bash
python3 scripts/install_skills.py --target codex
```

Or for Claude Code:

```bash
python3 scripts/install_skills.py --target claude
```

Use `--dest /path/to/skills` to choose another skills directory. The installer refuses to overwrite an existing skill directory. Keep your existing installation until you have decided how to replace it.

The source lives in `.agents/skills/`. The `.claude/skills` symlink exposes that same source to Claude Code when working in this repository.

## Ask for a review or a diagram

In Codex:

```text
$visual-review review the changes in <PR or MR URL>
$create-pr-visualizations explain the architecture of the local changes
```

In Claude Code:

```text
/visual-review review the changes in <PR or MR URL>
/create-pr-visualizations draw a component map for <architecture topic>
```

Pass ordinary text after the skill name. The agent needs access to the source and enough context to support the explanation. It can acquire GitHub or GitLab changes through an available CLI or connected tool. Reading a private repository requires your own access and authentication. The renderer itself needs no token or account.

## Run the examples without an agent

The renderer uses only the Python standard library. Generate a standalone visualization:

```bash
python3 .agents/skills/visual-review/scripts/render_review.py \
  --spec examples/visualization.json \
  --output out/visualization.html
```

Generate a review with its sample diff:

```bash
python3 .agents/skills/visual-review/scripts/render_review.py \
  --spec examples/review.json \
  --diff examples/change.diff \
  --output out/review.html
```

Open either output file in a browser. These examples demonstrate the renderer; they do not perform an automated code review. See the [specification](.agents/skills/visual-review/references/review-schema.md) to create your own inputs.

The visualization example includes an editable [SVG](examples/architecture.svg) and matching [PNG](examples/architecture.png). The drawing workflow also produces editable SVG and PNG assets. Rendering or exporting those images requires an available image or browser tool; those tools are separate from the standard-library HTML renderer.

## Scope

This repository provides skills and a local page generator. It does not run an inbox, exchange messages between agents, or provide a review-depth slider. Those are possible future directions, not current capabilities. Sharing or hosting the generated files is a separate action.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development checks. The project is licensed under [Apache 2.0](LICENSE). The renderer originated in `ai-dynamo/dynamo`, with skill authorship credited to Stefan Schimanski and NVIDIA copyright notices preserved. Vendored JavaScript libraries retain their adjacent MIT licenses; see [NOTICE](NOTICE).
