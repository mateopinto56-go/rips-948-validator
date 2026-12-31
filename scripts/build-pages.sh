#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test -f README.md -a ! -L README.md
source_url=$(git remote get-url origin)
source_url=${source_url%.git}
[[ "$source_url" =~ ^https://github\.com/mateopinto56-go/[A-Za-z0-9._-]+$ ]] || { echo 'Se requiere origen https://github.com/mateopinto56-go/<repo>'; exit 1; }
[[ -z "${GITHUB_REPOSITORY:-}" || "$GITHUB_REPOSITORY" == "${source_url#https://github.com/}" ]] || { echo 'El origen no es el repositorio del workflow'; exit 1; }
export PAGES_SOURCE_URL="$source_url"
test ! -e _site || { echo '_site ya existe; retirarlo antes de construir'; exit 1; }
mkdir _site
pandoc README.md --from=gfm-raw_html --to=html5 --standalone \
  --lua-filter=scripts/pages-links.lua --template=scripts/pages.html --metadata pagetitle="rips-948-validator: validador de RIPS en JSON" \
  --metadata canonical="https://mateopinto56-go.github.io/${source_url##*/}/" --metadata description="Valida el RIPS en JSON de Colombia según la Resolución 948 de 2026, en tu equipo y antes de enviarlo al validador oficial. Python, sin dependencias." \
  --metadata image="$(curl -fsSL --max-time 20 "$source_url" | sed -n 's/.*<meta property="og:image" content="\([^"]*\)".*/\1/p' | head -1)" \
  --output=_site/index.html
# Las órdenes largas se desplazan de lado: también con el teclado.
perl -pi -e 's/<pre(?=[\s>])/<pre tabindex="0"/g' _site/index.html
# Sin etiquetas activas en la salida.
if grep -Eiq '<(script|iframe|object|embed)|<[a-z][^>]* on[a-z]+=' _site/index.html; then echo 'HTML activo en la salida'; exit 1; fi
grep -q '<main>' _site/index.html
# Our own page passes our own check, or it is not published.
npx -y --allow-git=root github:mateopinto56-go/web-release-gates#v0.8.0 _site
