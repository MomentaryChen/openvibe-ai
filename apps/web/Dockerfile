# syntax=docker/dockerfile:1.7

FROM node:18-alpine AS base
ENV PNPM_HOME="/pnpm"
ENV PATH="${PNPM_HOME}:${PATH}"
RUN corepack enable && corepack prepare pnpm@9.15.9 --activate

FROM base AS builder
WORKDIR /app

ARG NEXT_PUBLIC_API_URL=
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL

COPY pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json ./apps/web/package.json

RUN pnpm install --frozen-lockfile --filter @openvibe/web...

COPY apps/web ./apps/web

RUN mkdir -p ./apps/web/public

RUN if [ ! -f ./apps/web/next.config.js ] && [ ! -f ./apps/web/next.config.mjs ] && [ ! -f ./apps/web/next.config.ts ]; then \
      printf "/** @type {import('next').NextConfig} */\nconst nextConfig = { output: 'standalone' };\nexport default nextConfig;\n" > ./apps/web/next.config.mjs; \
    fi

RUN pnpm --filter @openvibe/web build

FROM node:18-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV PORT=3000

COPY --from=builder /app/apps/web/public ./apps/web/public
COPY --from=builder /app/apps/web/.next/standalone ./
COPY --from=builder /app/apps/web/.next/static ./apps/web/.next/static

WORKDIR /app/apps/web
EXPOSE 3000
CMD ["node", "server.js"]
