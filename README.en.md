# rips-948-validator

Command-line validator (Python 3.12, stdlib only) for the per-invoice **Colombian RIPS JSON** under Resolución 948 de 2026 (Ministerio de Salud y Protección Social). It checks structure and tells you which field fails, with its JSON path.

The rules are those of **version 004 of Documento Técnico 1**, published by the Ministry on its [site](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) on 15 December 2026. **This changes the default:** it used to follow the first version (29 April 2026), the one attached to the resolution, which you now select with `--rules res-948-2026`. The last line of the output always says which rules were used.

Spanish (main) README: [README.md](README.md)

## Try it

```bash
git clone https://github.com/mateopinto56-go/rips-948-validator.git
cd rips-948-validator
python3 bin/rips-948-validator examples/invalido.sintetico.json
```

Exit code 0 = no errors (there may be warnings), 1 = errors, 2 = unreadable input. `--json` prints machine-readable output: `rules` (the rules used), `valid`, `errors` and `warnings`. It is plain ASCII: an `ñ` comes out as `\u00f1`. Files in `examples/` are synthetic: made up, not taken from any person or company. "Valid" means a file passes this program's checks, not that the official validator would approve it.

## What it checks

For the fields listed in the rules file: presence (including discharge and cause-of-death diagnoses), JSON types, sizes, date (`YYYY-MM-DD`) and date-time (`YYYY-MM-DD HH:MM`) formats, and `consecutivo` sequences, for the header, `usuarios[]` and every `servicios` section. Fields that may be empty take `null`, which is what the norm asks for; an empty string `""` in a string field of that kind gives a warning, not an error. `codMunicipioResidencia` and `codZonaTerritorialResidencia` need a value when the country of residence is Colombia (`170`). `registroSIRAS` must be `null` unless `tipoUsuario` is `10` or `14`; if it is and the value is `null` or empty you get a warning (a missing key is an error, as in any field), because 004 treats it as a notification, not a rejection (RVC095). There is also a warning when the document type is `SI` and the number does not have 10 digits (field U02), and when a procedure has an `idMIPRES` but its `numAutorizacion` does not have the 20 characters of the prescription (field P04). The requirement is in the norm; making it a warning is this program's choice, because the PDF does not say whether it is a rejection or a notification. The official validator may reject it. A newborn's `peso` must be 400 to 6000 grams (RVC058). No string may start or end with spaces, or consist only of spaces. String fields that do not take `null` (and those that become required because of the country of residence or the user type) may not contain invisible characters, such as the zero-width space (U+200B) (our own check, not a rule of the norm). No string may carry half a Unicode character, such as a lone `"\ud800"`: it is not valid text. There must be at least one user, and at least one service record per user (RVG03 and RVG07). No number may be negative, and `cantidadMedicamento`, `cantidadOS` and `diasTratamiento` must be greater than zero. The exception is `cantidadMedicamento` in a compounded medicine (`tipoMedicamento` `03`), where the norm asks for 0 in every active ingredient but the first. `diasTratamiento` is in whole days: the norm asks to round up, not to use fractions (field M15). Numbers take no decimals in either version: `vrServicio` with `5000.50` is an error, because Documento Técnico 1 (section 1.5, pages 7 and 8 of 004) only allows decimals in fields whose size includes them. Among the fields checked here that is only `concentracionMedicamento` (field M10): up to 10 whole digits and 14 decimals, counted as written (`0.50` has 2). For `cantidadOS` and `numConsultasCPrenatal` the norm's table gives a single number (5 and 2), read here as a maximum because the norm itself uses shorter values. Fields not covered yet are under Limits. A section name it does not know inside `servicios` (for example a typo) is reported as an error.

## Rules by version

One file per annex version in `rules/`, selected with `--rules NAME`; each file cites the page behind every rule. `res-948-2026-v004` (default) is version 004, 15 December 2026. `res-948-2026` is the first version, 29 April 2026. What changes in this program between them:

| Field | First version | Version 004 |
|---|---|---|
| `vrServicio` in `consultas` (C17) | up to 10 digits, `null` accepted | 1 to 15 digits, no `null` |
| `idMIPRES` (P03, M03, S03) | `null` or 19 to 25 characters | `null` or 1 to 19 |
| `numAutorizacion` in `procedimientos` (P04) | up to 30 characters | the same, and 20 if there is an `idMIPRES` (warning) |
| `registroSIRAS` (U12) | only for `tipoUsuario` `10` | for `10` and `14` |
| `registroSIRAS` `null` or empty (RVC095) | error | warning |
| Document number of type `SI` (U02) | no rule of its own | 10 digits (warning) |
| Newborn's `peso` (N08, RVC058) | 500 to 5000 g, not checked by this program | 400 to 6000 g |
| CIE-11 fields, `codigoVIDA` and `vrDispensacion` | they exist, not checked by this program | checked when present; one warning if missing |

## Norm source

Resolución 948 de 2026 (14 May 2026) repealed Resolución 2275 de 2023, 558 and 1884 de 2024: <https://www.minsalud.gov.co/Normatividad_Nuevo/Resolucion%20No%2000948%20de%202026.pdf>. The default rules follow [Documento Técnico 1, version 004](https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/campos-datos-validacion-rips-fev-doc-tec1-v04-nov2026.pdf), sections 4 and 6. The PDF cover says November 2026 and the Ministry's [site](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) lists it as of 15 December 2026. The first version is in the PDF of the resolution ("Lanzamiento", 29 April 2026).

**In force since:** the PDF gives no date of application, although article 10 of the resolution asks for one. The site announced for 9 December 2026 a release of the official validator that already uses several of these changes (SIRAS for `10` and `14`, document type `SI`). That is why 004 is the default.

**What has been checked:** the field tables (section 4) and the rule tables (section 6) of both Ministry PDFs, field by field. We have not compared the results with the official validator.

## Limits

Structure only: no SISPRO reference-table lookups, no sums, no CUV. Of the RVG/RVC rules it covers only RVG03, RVG07, RVC058, RVC095 (without checking it against the coverage) and, in part, data type and size (RVG04, RVG05). Not the official validator. It does not check that the first active ingredient of a compounded medicine carries its quantity. It does not check that a cause of death is given when the patient died. It checks 191 of the 192 fields of version 004. The one left out is the newborn's `numDocumentoIdentificacion` (N03): the table says it is a number (page 82), but the examples in the same PDF and from the Ministry write it in quotes. The CIE-11 fields, `codigoVIDA` and `vrDispensacion` (57 fields) are checked for type and size when present. If keys are missing there is a single warning per file with how many, not an error. The document asks for every field, with `null` or `0` when there is no data (page 8), but does not say whether a missing key is a rejection. `codigoVIDA` becomes mandatory when the IHCE system starts operating. For `vrDispensacion` the document asks for `0` when it does not apply; `null` also passes here, because its size is 0-15. In `medicamentos` there is a warning if `codDiagnosticoPrincipalCIE11` comes without its name (M25). Fields outside the rules of the chosen version are ignored. A whole number written as `5000.0` or `5e3` is read as 5000 and is not an error; we have not checked whether the official validator accepts it written that way. Three examples that the Ministry still links as correct (medicines, other services and procedures, June 2026) give errors with 004, because their `idMIPRES` has 20 and 24 characters, and pass with `--rules res-948-2026`. We follow the PDF, which says that the document prevails when they differ (page 8). Two more examples from the Ministry give an error with both versions because of a slip in the example itself: the emergency one has the date `2026-0-22 23:21`, and the one for an invoice without a contract (`RIPS_ERT3000.JSON`) lacks the `registroSIRAS` key, which is in the field table (U12) and in the other examples. In `otrosServicios`, 004 asks for 20 characters in `numAutorizacion` when the "presupuesto máximo" pays (S02). The RIPS does not say who pays, so this is not checked. In fields that take `null`, including `numFactura`, invisible characters are not reported.
