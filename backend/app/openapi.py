"""Exporta el contrato OpenAPI: ``python -m app.openapi > ../docs/api/openapi.json``.

El frontend genera sus tipos TypeScript a partir de este archivo (``npm run gen:api``),
de modo que el contrato API ↔ UI tiene una única fuente de verdad. CI verifica que
el archivo versionado esté al día.
"""

from __future__ import annotations

import json

from app.main import create_app

if __name__ == "__main__":
    print(json.dumps(create_app().openapi(), ensure_ascii=False, indent=2))
