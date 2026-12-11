# Nano Banana Claude Code Skills

Claude Code skills that help you work with the Nano Banana MCP server. One model (Nano Banana 3) does all generation and editing, so there is no model-selection skill.

## Available Skills

| Skill | Description |
|-------|-------------|
| image-generation-workflow.md | Which tool to use, prompting tips, and how to keep editing an image |
| image-reference-workflow.md | Reference images, character consistency, and the image catalog |

## Installation

Claude Code skills live in ~/.claude/skills/. Each skill is a directory with a SKILL.md file.

```bash
mkdir -p ~/.claude/skills
for skill in image-generation-workflow image-reference-workflow; do
  mkdir -p ~/.claude/skills/$skill
  cp skills/${skill}.md ~/.claude/skills/$skill/SKILL.md
done
```
