# mATRIC frontend

The dashboard: a React application built with Vite, Chakra UI, TanStack Router and TanStack Query. It shows the live agents and their telemetry, places them on a map, runs the emulator wizard, and gives administrators the user management screens. It talks to the backend through the client in `src/client`, which is generated from the API's OpenAPI document.

The documentation lives in the repository's `docs/` folder. [Run the platform locally](../docs/get-started/run-locally.md) covers starting the whole stack, and [the emulator](../docs/guides/the-emulator.md) covers the wizard.

## Layout

```
src/
  client/            generated API client; regenerate rather than edit
  components/        shared and feature components
  hooks/             authentication and data hooks
  lib/               the API address, token storage and small utilities
  routes/            one file per page; routeTree.gen.ts is generated
  theme.tsx          the Chakra theme
__tests__/           the test suite, run with Vitest
```

## Configuration

The build reads two values from `frontend/.env`, copied from `frontend/.env.example`: `VITE_API_URL`, the address of the backend, which Docker Compose sets from `DOMAIN` at build time, and `VITE_MAPBOX_TOKEN` for the map. Both are baked in at build time, so a change needs a rebuild.

## Working on it

Node 22, as `.nvmrc` records.

```bash
npm ci
npm run dev            # development server against the API in .env
npm run lint           # Biome, applying its fixes
npx tsc --noEmit       # type check
npm test               # Vitest
npm run test:coverage  # with the coverage thresholds CI enforces
```

The same checks run in continuous integration on every pull request.

## Regenerating the client

When the API changes, export the backend's `openapi.json` into this folder and run `npm run generate-client`, then review the result: `services.ts` carries a small hand written bridge for the emulator request, which the generator does not know about.
