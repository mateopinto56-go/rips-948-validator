# rips-948-validator

Command-line validator (Python 3.12, stdlib only) for the per-invoice **Colombian RIPS JSON** under Resolución 948 de 2026 (Ministerio de Salud y Protección Social). It checks structure and tells you which field fails, with its JSON path.

Spanish (main) README: [README.md](README.md)

## Try it

```bash
git clone https://github.com/mateopinto56-go/rips-948-validator.git
cd rips-948-validator
python3 bin/rips-948-validator examples/invalido.sintetico.json
```

Exit code 0 = valid, 1 = errors, 2 = unreadable input. `--json` prints machine-readable output. Files in `examples/` are synthetic.

## What it checks

Required fields, JSON types, sizes, date (`YYYY-MM-DD`) and date-time (`YYYY-MM-DD HH:MM`) formats and `consecutivo` sequences for the header, `usuarios[]` and every `servicios` section. A section name it does not know inside `servicios` (for example a typo) is reported as an error. Rules are one file per annex version in `rules/` (select with `--rules NAME`).

## Norm source

Resolución 948 de 2026 (14 May 2026) repealed Resolución 2275 de 2023, 558 and 1884 de 2024: <https://www.minsalud.gov.co/Normatividad_Nuevo/Resolucion%20No%2000948%20de%202026.pdf>. Rules follow its Documento Técnico 1 (version "Lanzamiento", 29 April 2026), section 4.

## Limits

Structure only: no SISPRO reference-table lookups, no RVG/RVC validation rules, no sums, no CUV. Not the official validator. Later annex changes are tracked as issues.
