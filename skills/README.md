# Nano Banana Claude Code Skills

These are Claude Code skills that help you work with the Nano Banana MCP server more
effectively. Skills give Claude Code pre-loaded knowledge and workflows so you don't have
to explain the same context every session.

## Available Skills

| Skill | Description |
|-------|-------------|
| `image-generation-workflow.md` | Master orchestrator — generation, editing, aspect ratios, prompt tips |
| `ai-image-model-selector.md` | Decide which model (Nano Banana 2 vs Pro vs budget) based on your task |
| `image-reference-workflow.md` | Upload user photos / URL references for character-consistent generation |

## Installation

Claude Code skills live in `~/.claude/skills/`. Each skill is a directory with a `SKILL.md` file.

```bash
# Create skills directory (if it doesn't exist)
mkdir -p ~/.claude/skills

# Install all Nano Banana skills
for skill in image-generation-workflow ai-image-model-selector image-reference-workflow; do
  mkdir -p ~/.claude/skills/$skill
  cp skills/${skill}.md ~/.claude/skills/$skill/SKILL.md
done
```

Or install individually:

```bash
mkdir -p ~/.claude/skills/image-generation-workflow
cp skills/image-generation-workflow.md ~/.claude/skills/image-generation-workflow/SKILL.md
```

## Customizing Skills

After installing, edit the skill files to replace placeholders with your actual values:

```bash
# Replace YOUR_SERVER_URL with your Cloudflare tunnel domain
sed -i '' 's/YOUR_SERVER_URL/mcp.yourdomain.com/g' ~/.claude/skills/*/SKILL.md

# Or open in your editor
open ~/.claude/skills/image-generation-workflow/SKILL.md
```

Key values to customize:
- `YOUR_SERVER_URL` — your Cloudflare tunnel domain (e.g. `mcp.yourdomain.com`)
- `YOUR_UPLOAD_TOKEN` — token for the upload endpoint (if using asset catalog)
- `YOUR_DOWNLOAD_TOKEN` — token for the download endpoint (if using asset catalog)
- Named references — add your own character/brand images to `REFERENCE_REGISTRY`

## How Skills Work

When you ask Claude Code to generate an image, it automatically invokes the matching skill
based on your request. Skills are triggered by keywords in their `description` frontmatter.

Examples:
- "generate an image of..." → triggers `image-generation-workflow`
- "which model should I use for..." → triggers `ai-image-model-selector`
- "use this photo as reference" → triggers `image-reference-workflow`

No manual invocation needed — Claude Code picks the right skill automatically.

## Creating Your Own Skills

Use the `image-generation-workflow.md` as a template. Key parts:

```markdown
---
name: my-character-workflow
description: "Describe when this skill should trigger. Include trigger keywords."
---
# My Character Workflow

Instructions for Claude Code when working with [your character/use case]...
```

See the [Claude Code Skills documentation](https://docs.anthropic.com/claude-code) for
the full skill specification.
