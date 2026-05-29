---
description: Backend standards for Python and FastAPI services
globs: "{packages/ai-engine/**,packages/database/**}/*.py"
alwaysApply: false
---

# Backend Rule (Python / FastAPI)

## Scope

This rule applies to all Python files under:

- `packages/ai-engine/**`
- `packages/database/**`

## Technology Standards

- Use Python 3.11 or newer.
- Build HTTP services with FastAPI using async architecture (`async` / `await`) where appropriate.
- Use strict Pydantic V2 validation for request, response, and domain data models.

## Code Style Requirements

- Every function must include explicit type hints for all parameters and return values.
- Every class must include clear type annotations for attributes and method signatures.
- Every function and class must include concise, useful docstrings describing intent, inputs, outputs, and behavior.

## Core AI Prompt Principle

- Never hardcode AI system prompts directly inside Python source code.
- All system prompts must be stored as standalone text files under `packages/ai-engine/prompts/`.
- Python modules must load prompt content from those external files.
