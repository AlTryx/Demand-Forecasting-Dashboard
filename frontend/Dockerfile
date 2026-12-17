FROM node:22-slim

ENV NEXT_TELEMETRY_DISABLED=1

RUN npm install -g pnpm@11.7.0

WORKDIR /app

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .

EXPOSE 3000

CMD ["pnpm", "dev", "-H", "0.0.0.0"]
