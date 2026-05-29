---
description: Frontend standards for Next.js and TypeScript web app
globs: "apps/web/**/*.{ts,tsx}"
alwaysApply: false
---

# Frontend Rule (Next.js / TypeScript)

## Scope

This rule applies to all TypeScript files under `apps/web/**`:

- `*.ts`
- `*.tsx`

## Technology Standards

- Use Next.js 14+ with App Router.
- Use React 18+.
- Use TailwindCSS for styling.
- Use TypeScript with strict, explicit types in app code.

## Visual Style Direction

- Design style: minimal, modern, and tech-forward.
- Dark mode first.
- Base background color: `#0A0A0A`.
- Base text color: `#F5F5F5`.
- Prefer subtle glow borders and glassmorphism-like surfaces where appropriate.

## Core Frontend Principles

- Interactive client components must include `'use client'` at the top of the file.
- API requests must be wired correctly to backend FastAPI services.
- Keep request boundaries clear: UI interaction in client components, data orchestration in the appropriate app/router layer.
