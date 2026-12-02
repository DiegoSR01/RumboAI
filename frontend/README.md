# RumboAI · Frontend

Next.js 16 (App Router) + TypeScript estricto + Tailwind 4 + React-Leaflet.

```bash
npm ci
cp .env.example .env.local   # NEXT_PUBLIC_API_URL y, opcionalmente, Supabase
npm run dev                  # http://localhost:3000
npm run gen:api              # regenera tipos desde ../docs/api/openapi.json
npm run lint && npm run typecheck && npm test && npm run build
```

Sin variables de Supabase la app funciona en modo invitado (búsqueda y mapa).
