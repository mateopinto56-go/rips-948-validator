# rips-948-validator

Command-line validator (Python 3.12, stdlib only) for the per-invoice **Colombian RIPS JSON** under Resolución 948 de 2026 (Ministerio de Salud y Protección Social). It checks structure and tells you which field fails, with its JSON path.

The rules come from the first version of Documento Técnico 1 (29 April 2026), the one attached to the resolution. The Ministry now publishes [version 004](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) and this program does not follow it yet: it can report errors for data that 004 accepts (see [Limits](#limits)).

Spanish (main) README: [README.md](README.md)

## Try it

```bash
git clone https://github.com/mateopinto56-go/rips-948-validator.git
cd rips-948-validator
python3 bin/rips-948-validator examples/invalido.sintetico.json
```

Exit code 0 = no errors (there may be warnings), 1 = errors, 2 = unreadable input. `--json` prints machine-readable output: `valid`, `errors` and `warnings`. It is plain ASCII: an `ñ` comes out as `\u00f1`. Files in `examples/` are synthetic: made up, not taken from any person or company. "Valid" means a file passes this program's checks, not that the official validator would approve it.

## What it checks

For the fields listed in the rules file: presence (including discharge and cause-of-death diagnoses), JSON types, sizes, date (`YYYY-MM-DD`) and date-time (`YYYY-MM-DD HH:MM`) formats, and `consecutivo` sequences, for the header, `usuarios[]` and every `servicios` section. Fields that may be empty take `null`, which is what the norm asks for; an empty string `""` in a string field of that kind gives a warning, not an error. `codMunicipioResidencia` and `codZonaTerritorialResidencia` need a value when the country of residence is Colombia (`170`), and `registroSIRAS` needs one when `tipoUsuario` is `10` and must be `null` otherwise. No string may start or end with spaces, or consist only of spaces. String fields that do not take `null` (and those that become required because of the country of residence or the user type) may not contain invisible characters, such as the zero-width space (U+200B) (our own check, not a rule of the norm). No string may carry half a Unicode character, such as a lone `"\ud800"`: it is not valid text. There must be at least one user, and at least one service record per user (RVG03 and RVG07). No number may be negative, and `cantidadMedicamento`, `cantidadOS` and `diasTratamiento` must be greater than zero. The exception is `cantidadMedicamento` in a compounded medicine (`tipoMedicamento` `03`), where the norm asks for 0 in every active ingredient but the first. `diasTratamiento` is in whole days: the norm asks to round up, not to use fractions (field M15). Numbers take no decimals: `vrServicio` with `5000.50` is an error, because Documento Técnico 1 (section 1.5, pages 6 and 7) only allows decimals in fields whose size includes them. Among the fields checked here that is only `concentracionMedicamento` (field M10): up to 10 whole digits and 14 decimals, counted as written (`0.50` has 2). For `cantidadOS` and `numConsultasCPrenatal` the norm's table gives a single number (5 and 2), read here as a maximum because the norm itself uses shorter values. Fields not covered yet are under Limits. A section name it does not know inside `servicios` (for example a typo) is reported as an error. Rules are one file per annex version in `rules/` (select with `--rules NAME`), and each file cites its source.

## Norm source

Resolución 948 de 2026 (14 May 2026) repealed Resolución 2275 de 2023, 558 and 1884 de 2024: <https://www.minsalud.gov.co/Normatividad_Nuevo/Resolucion%20No%2000948%20de%202026.pdf>. Rules follow its Documento Técnico 1 (version "Lanzamiento", 29 April 2026), section 4.

**What has been checked:** the independent review of these rules could only use a copy of version 002 of Documento Técnico 1 published on Scribd, not the Ministry's official PDF. In that copy `vrServicio` in `consultas` takes 1 to 15 digits; here, up to 10. It did not confirm the page numbers noted in the rules file. The 29 numeric fields (type, size, decimals and page) were later compared with the official PDF and match it, that 10 included; the string fields were not. Before relying on a result, compare it with the current version of the document.

## Limits

Structure only: no SISPRO reference-table lookups, no sums, no CUV. Of the RVG/RVC rules it covers only RVG03, RVG07 and, in part, data type and size (RVG04, RVG05). Not the official validator. It does not check that the first active ingredient of a compounded medicine carries its quantity. It does not check that a cause of death is given when the patient died. Not checked yet: CIE-11 fields, `codigoVIDA`, `vrDispensacion` and the newborn's `numDocumentoIdentificacion`; fields outside the rules are ignored. A whole number written as `5000.0` or `5e3` is read as 5000 and is not an error; we have not checked whether the official validator accepts it written that way. Later versions of Documento Técnico 1 are not included. Compared with 004 (published on 15 December 2026), this program reports an error in at least three cases which that version accepts: a `registroSIRAS` value when `tipoUsuario` is `14` (004 asks for it), an `idMIPRES` shorter than 19 characters, and a `vrServicio` in `consultas` longer than 10 digits. In fields that take `null`, including `numFactura`, invisible characters are not reported.
