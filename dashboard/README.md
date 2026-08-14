# Micrositio Multas oficiales

Explorador editorial de multas de vehículos oficiales, pensado para publicarse en GitHub Pages.

## Desarrollo local

Requiere Node.js 22 o posterior.

```bash
npm ci
npm run dev
```

## Verificación

```bash
npm test
npm run build:pages
```

`build:pages` genera en `dist-static/` una versión lista para Pages e incluye `.nojekyll`. Para simular un repositorio publicado bajo una subruta:

```bash
npm run build
node scripts/build-static.mjs --pages --base /nombre-del-repositorio/
node --test tests/static-build.test.mjs
```

## Publicación

El workflow `.github/workflows/pages.yml` compila y publica automáticamente cada cambio que llegue a `main`. Detecta si el repositorio es un sitio raíz (`usuario.github.io`) o un sitio de proyecto y ajusta las rutas públicas.

En GitHub hay que elegir **GitHub Actions** como fuente en **Settings → Pages** una sola vez.
