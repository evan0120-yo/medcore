# syntax=docker/dockerfile:1

FROM node:22-alpine AS runtime

RUN npm install -g pnpm

WORKDIR /app

COPY apps/web/package.json apps/web/pnpm-lock.yaml apps/web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY apps/web ./

EXPOSE 5173

CMD ["pnpm", "dev"]
