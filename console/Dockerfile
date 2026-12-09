# OnePledge console (SPEC 4.1; docs/layer3/SPEC_DECISIONS.md decision 68). Build context: console.
# The image holds Next's standalone server and no secret. The bank URLs are build arguments
# (SPEC_DECISIONS 71). At run time Compose passes the server routes' settings: REGISTRY_URL,
# REGISTRY_AUDITOR_API_KEY, OPERATOR_PASSWORD_HASH and CONSOLE_SESSION_SECRET (SPEC_DECISIONS 106).
# None is a build argument, so none can be inlined into the browser bundle.
#   docker build -t onepledge-stack/console:local console
FROM node:22-slim AS deps
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci --no-audit --no-fund

FROM node:22-slim AS build
WORKDIR /app
# The banks' public base URLs, inlined into the browser bundle at build time (SPEC_DECISIONS 71).
# URLs only, never a key. Unset, next.config.ts uses the stack's published ports.
ARG NEXT_PUBLIC_BANK_HARBOR_URL
ARG NEXT_PUBLIC_BANK_NORTHGATE_URL
ARG NEXT_PUBLIC_BANK_CALDER_URL
ENV NEXT_TELEMETRY_DISABLED=1 \
    CONSOLE_STANDALONE=1 \
    NEXT_PUBLIC_BANK_HARBOR_URL=$NEXT_PUBLIC_BANK_HARBOR_URL \
    NEXT_PUBLIC_BANK_NORTHGATE_URL=$NEXT_PUBLIC_BANK_NORTHGATE_URL \
    NEXT_PUBLIC_BANK_CALDER_URL=$NEXT_PUBLIC_BANK_CALDER_URL
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
# /app stays owned by root and read-only to the runtime user, as in the other images
# (SPEC_DECISIONS 68): the server reads its files and writes none.
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
RUN useradd --system --uid 10001 --no-create-home onepledge

USER onepledge
EXPOSE 3000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:' + process.env.PORT + '/healthz').then((r) => process.exit(r.status === 200 ? 0 : 1), () => process.exit(1))"

CMD ["node", "server.js"]
