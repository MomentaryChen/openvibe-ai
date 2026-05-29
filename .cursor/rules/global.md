---
description: Global vision and universal conventions for openvibe-ai monorepo
alwaysApply: true
---

# openvibe-ai Global Rule

## Project Identity

- Project name: `openvibe-ai`
- Repository architecture: `pnpm` monorepo
- Primary structure:
  - `apps/`: runnable applications
  - `packages/`: reusable libraries and domain modules
  - `docs/`: architecture and product documentation

## Product Vision

openvibe-ai is a context-aware urban life decision engine focused on fuzzy human context and vibe signals. It recommends 1-3 personalized options for city activities (food, drinks, and entertainment) based on current vibe inputs.

## Universal Naming Convention

- Folder names must use lowercase kebab-case.
- File names must use lowercase kebab-case.
- Avoid snake_case and camelCase in filesystem paths.

## Git Commit Convention

- All commit messages must follow Conventional Commits.
- Use standard prefixes such as:
  - `feat:`
  - `fix:`
  - `docs:`
  - `refactor:`
  - `test:`
  - `chore:`
