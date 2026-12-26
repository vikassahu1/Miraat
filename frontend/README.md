# Miraat frontend

```
pnpm install
pnpm dev            # http://localhost:3000, proxies /api to the backend
pnpm gen:api        # after backend/openapi.json changes
pnpm lint && pnpm typecheck && pnpm test && pnpm build
pnpm e2e            # needs a build and Google Chrome; the API is mocked
```

| Variable | Use |
|---|---|
| `BACKEND_URL` | Where `/api` goes. Default `http://localhost:8000`. Read at build time. |
| `NEXT_PUBLIC_DEMO_MODE` | `true` shows `/design`. Read at build time. |
