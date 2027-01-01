# rips-948-validator

Command-line validator for the per-invoice **Colombian RIPS JSON** under Resolución 948 de 2026 (Ministerio de Salud y Protección Social). It tells you which field fails, with its JSON path, before you send the file to the official validator.

- It checks the structure, the CUPS codes of consultations and procedures, the CIE-10 codes, those of other SISPRO tables ([which ones](#what-it-checks)) and the rules that compare one value with another.
- The file never leaves your computer.
- It needs Python 3.12 or newer, stdlib only; check with `python3 --version`.

![A terminal: the validator lists the 7 errors of the invalid example, each with its field, and says OK to the valid one.](docs/demo.svg)

The rules are those of **version 004 of Documento Técnico 1**, published by the Ministry on its [site](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) on 15 December 2026.

**This changes the default:** it used to follow the first version (29 April 2026), the one attached to the resolution, which you now select with `--rules res-948-2026`.

If the file could be read, the last line of the output says which rules were used; with `--json`, the field `rules` does.

Spanish (main) README: [README.md](README.md)

## Try it

```bash
git clone https://github.com/mateopinto56-go/rips-948-validator.git
cd rips-948-validator
python3 bin/rips-948-validator examples/invalido.sintetico.json
```

Output (shortened; messages are in Spanish):

```
$.usuarios[0].fechaNacimiento: formato invalido, se espera AAAA-MM-DD
$.usuarios[0].servicios.consultas[0].codPrestador: campo obligatorio ausente
$.usuarios[0].servicios.consultas[0].codConsulta: tamano 4 fuera de lo permitido (6)
7 error(es) [res-948-2026-v004]
```

`$` is the file, and counting starts at 0: `usuarios[0]` is the first user in the file, usually the one with `consecutivo` 1.

With your file:

```bash
python3 bin/rips-948-validator /path/to/your-invoice.json
```

With [uv](https://docs.astral.sh/uv/) there is nothing to clone. One command, with your file:

```bash
uvx --from git+https://github.com/mateopinto56-go/rips-948-validator rips-948-validator factura.json
```

Exit code 0 = no errors (there may be warnings), 1 = errors, 2 = unreadable input or a mistake in the command, such as a rules name that does not exist. `--json` prints machine-readable output: `rules` (the rules used), `valid`, `errors` and `warnings`. It is plain ASCII: an `ñ` comes out as `\u00f1`. Files in `examples/` are synthetic: made up, not taken from any person or company. "Valid" means a file passes this program's checks, not that the official validator would approve it.

## A real case

The emergency example that the Ministry publishes as correct has a date whose month is zero, `2026-0-22 23:21`. It is easy to miss by eye. The program names the place:

```
$.usuarios[0].servicios.urgencias[0].fechaInicioAtencion: tamano 15 fuera de lo permitido (16)
1 error(es) [res-948-2026-v004]
```

## What the patient paid

Four fields have to agree: the purpose of the visit, the payment concept, the value and the invoice of the payment. The program compares them with version 004 of the rules, the default. A family planning visit (`19`) with a "cuota moderadora" (`02`) gives:

```
$.usuarios[0].servicios.consultas[0].conceptoRecaudo: debe ser 05, no aplica, con valorPagoModerador en 0: la finalidad informada no lleva pago del usuario (RVC084)
```

| If in the record… | then… | Rule of the document |
|---|---|---|
| `conceptoRecaudo` is `02` ("cuota moderadora") or `03` (shared payment of a voluntary plan) | `valorPagoModerador` is 1 or more | RVC060, rejection; not checked in `otrosServicios` |
| `conceptoRecaudo` is `05` (does not apply) | `valorPagoModerador` is 0 | RVC061, rejection; in `otrosServicios`, field S14, warning |
| `conceptoRecaudo` is `05` (does not apply) | `numFEVPagoModerador` is `null` | fields C20, P19, M22 and S15, warning |
| the visit has `finalidadTecnologiaSalud` `11`, `12`, `14`, `19` to `25` or `27` | `conceptoRecaudo` is `05` | RVC084, rejection |
| `conceptoRecaudo` is `04` (advance) | it goes in the electronic invoice, not in the RIPS | RVC092, notification: a warning here |

## What it checks

- For the fields listed in the rules file: presence (including discharge and cause-of-death diagnoses), JSON types (a string in quotes, `C`, or a number without quotes, `N`), sizes from the "Tamaño" column of Documento Técnico 1 (for example `codConsulta` = 6, `codPrestador` = 12), and date (`YYYY-MM-DD`) and date-time (`YYYY-MM-DD HH:MM`) formats, which must be real dates (`2026-02-30` is an error).
- These checks cover the header (`numDocumentoIdObligado`, `numFactura`, `tipoNota`, `numNota`), `usuarios[]` and every `servicios` section (`consultas`, `procedimientos`, `urgencias`, `hospitalizacion`, `recienNacidos`, `medicamentos`, `otrosServicios`).
- `consecutivo` must start at 1 and go up by one, with no repeats, in `usuarios` and in every service array.
- Fields that may be empty take `null`, which is what the norm asks for; an empty string `""` in a string field of that kind gives a warning, not an error.
- `codMunicipioResidencia` and `codZonaTerritorialResidencia` need a value when the country of residence is Colombia (`170`).
- `registroSIRAS` must be `null` unless `tipoUsuario` is `10` or `14`; if it is and the value is `null` or empty you get a warning (a missing key is an error, as in any field), because 004 treats it as a notification, not a rejection (RVC095).
- There is also a warning when the document type is `SI` and the number does not have 10 digits (field U02), and when a procedure has an `idMIPRES` but its `numAutorizacion` does not have the 20 characters of the prescription (field P04). The requirement is in the norm; making it a warning is this program's choice, because the PDF does not say whether it is a rejection or a notification. The official validator may reject it.
- A newborn's `peso` must be 400 to 6000 grams (RVC058). No string may start or end with spaces, or consist only of spaces.
- String fields that do not take `null` (and those that become required because of the country of residence or the user type) may not contain invisible characters, such as the zero-width space (U+200B) (our own check, not a rule of the norm).
- No string may carry half a Unicode character, such as a lone `"\ud800"`: it is not valid text.
- There must be at least one user, and at least one service record per user (RVG03 and RVG07).
- No number may be negative, and `cantidadMedicamento`, `cantidadOS` and `diasTratamiento` must be greater than zero. The exception is `cantidadMedicamento` in a compounded medicine (`tipoMedicamento` `03`), where the norm asks for 0 in every active ingredient but the first.
- `diasTratamiento` is in whole days: the norm asks to round up, not to use fractions (field M15).
- Numbers take no decimals in either version: `vrServicio` with `5000.50` is an error, because Documento Técnico 1 (section 1.5, pages 7 and 8 of 004) only allows decimals in fields whose size includes them. Among the fields checked here that is only `concentracionMedicamento` (field M10): up to 10 whole digits and 14 decimals, counted as written (`0.50` has 2).
- For `cantidadOS` and `numConsultasCPrenatal` the norm's table gives a single number (5 and 2), read here as a maximum because the norm itself uses shorter values.
- Fields not covered yet are under Limits. A section name it does not know inside `servicios` (for example a typo) is reported as an error.

- With version 004 the codes in these fields must also exist in their **SISPRO table**: CUPS in consultations and procedures (RVC096, a rejection), CIE-10, document type, user type, sex, country, municipality, area, sick leave, modality, service group and service, purpose, cause, way of admission, discharge destination, type of diagnosis, of medicine and of other services, payment concept and note type.
- The table must also accept the code **in that service**. Of the 34 purposes, 17 exist but are not valid in a consultation: `14`, `26` and `28` to `42`, such as `32`, promotion of healthy eating. In procedures `21` is not valid; in emergencies and hospital stays, causes `40` and `41`; in hospital stays, ways of admission `01` and `04`. The message lists the valid ones.
- A code that is still in the table but switched off gives a warning.
- The copy of the tables is [`rules/tablas-sispro.json`](rules/tablas-sispro.json); its date appears in the message when a code is not in its table or is switched off.
- Version 004 also gets 28 rules that compare values with each other or with today's date (RVG12, RVG13, RVC006, RVC007, RVC013, RVC038 to RVC043, RVC045, RVC046, RVC050, RVC057, RVC060, RVC061, RVC066, RVC079 to RVC081, RVC084, RVC086 to RVC089, RVC094 and RVC097): care before birth or in the future, discharge before admission, repeated diagnoses or users, a document type that does not fit the age, no cause of death when the patient died (RVC042), a device, supply or complementary service without the person who ordered it (RVC050), and others. The ones the norm treats as notifications are warnings.
- Each message carries the number of its rule.

## Rules by version

One file per annex version in `rules/`, selected with `--rules NAME`; each file cites the page behind every rule. [`res-948-2026-v004`](rules/res-948-2026-v004.json) (default) is version 004, 15 December 2026. [`res-948-2026`](rules/res-948-2026.json) is the first version, 29 April 2026. What changes in this program between them:

| Field | First version | Version 004 |
|---|---|---|
| `vrServicio` in `consultas` (C17) | up to 10 digits, `null` accepted | 1 to 15 digits, no `null` |
| `idMIPRES` (P03, M03, S03) | `null` or 19 to 25 characters | `null` or 1 to 19 |
| `numAutorizacion` in `procedimientos` (P04) | up to 30 characters | the same, and 20 if there is an `idMIPRES` (warning) |
| `registroSIRAS` (U12) | only for `tipoUsuario` `10` | for `10` and `14` |
| `registroSIRAS` `null` or empty (RVC095) | error | warning |
| Document number of type `SI` (U02) | no rule of its own | 10 digits (warning) |
| Newborn's `peso` (N08, RVC058) | 500 to 5000 g, not checked by this program | 400 to 6000 g |
| SISPRO tables and rules between fields | not checked by this program | checked |
| CIE-11 fields, `codigoVIDA` and `vrDispensacion` | they exist, not checked by this program | checked when present; one warning if missing |

## Norm source

Resolución 948 de 2026 (14 May 2026) regulates the RIPS as support for the electronic health invoice and repealed Resoluciones 2275 de 2023, 558 and 1884 de 2024: <https://www.minsalud.gov.co/Normatividad_Nuevo/Resolucion%20No%2000948%20de%202026.pdf>. The default rules follow [Documento Técnico 1, version 004](https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/campos-datos-validacion-rips-fev-doc-tec1-v04-nov2026.pdf), sections 4, 5 and 6. The PDF cover says November 2026 and the Ministry's [site](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) lists it as of 15 December 2026. The first version is in the PDF of the resolution ("Lanzamiento", 29 April 2026).

**In force since:** the PDF gives no date of application, although article 10 of the resolution asks for one. The site announced for 9 December 2026 a release of the official validator that already uses several of these changes (SIRAS for `10` and `14`, document type `SI`). That is why 004 is the default.

**What has been checked:** the field tables (section 4) and the rule tables (sections 5 and 6) of both Ministry PDFs, field by field. We have not compared the results with the official validator.

Summary of the resolution by a third party, in Spanish: <https://www.cerlatam.com/normatividad/minsalud-resolucion-948-de-202614-may-2026/>. Previous norm, for historical reference only: Resolución 2275 de 2023, Anexo Técnico 1.

## Limits

- The SISPRO tables are a copy from 24 December 2026: a code the Ministry enables later is an error here until the copy is updated.
- Only the fields named above are looked up. Not looked up, for example: CIE-11 codes, `codPrestador`, `codTecnologiaSalud`, `unidadMedida`, `formaFarmaceutica` and `unidadMinDispensa`.
- A code that is not in its table, or that the table does not accept in that service, is an error. For the tables other than CUPS that is this program's choice: the document says to look at the column of the service (fields C08, P10, R03, H02 and H05) and rejects content that does not correspond (RVG06), but does not name each case.
- The columns by service were read on 31 December 2026. The [knowledge base](https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/base-conocimiento-fevrips.zip) of the Ministry's help desk (questions 102, 106 and 107) confirms that the purposes marked "Consultas = NO" are not for consultations.
- With a "cuota moderadora" (`02`) and a value of 0, the program says nothing if another procedure, medicine or other service of that user carries the value: the document asks for it in only one of the records of the order (P18, M21 and S14), and the RIPS does not say which records belong to the same order. Nor does it in a credit note (`NC`), where that value is always 0 (M21).
- `RVC060` and `RVC061` name the fields C19, P18 and M21, not the one of `otrosServicios` (S14). That is why the first is not checked there, and the second gives a warning.
- `RVC060` speaks of a "bono o vale de plan voluntario". The table `conceptoRecaudo` does not have that name; its only concept for voluntary plans is `03`, and that is how it is read here.
- The consultation example in the document itself (page 42) has purpose `11` with a "cuota moderadora", which `RVC084` rejects. We follow the rule.
- A CUPS code that is still in the table but switched off gives a warning, and the official validator may reject it.
- A MIPRES code in `codProcedimiento` is an error, because that field is looked up in the CUPS table.
- No comparison with the XML electronic invoice and no sums. It does not produce the CUV: only the Ministry's Mecanismo Único de Validación does.
- Of the RVG/RVC rules it covers only the ones named above, RVG03, RVG07, RVC058, RVC095 (without checking it against the coverage), RVC096 (only in consultations and procedures) and, in part, data type and size (RVG04, RVG05).
- Not the official validator. It does not check that the first active ingredient of a compounded medicine carries its quantity.
- It checks 191 of the 192 fields of version 004. The one left out is the newborn's `numDocumentoIdentificacion` (N03): the table says it is a number (page 82; page numbers are those of the PDF viewer, because the document has none), but the examples in the same PDF (pages 89, 122 and 127) and from the Ministry write it in quotes. The program reports nothing for it, whichever way it is written.
- The CIE-11 fields, `codigoVIDA` and `vrDispensacion` (57 fields, only with version 004) are checked for type and size when present. If keys are missing there is a single warning per file with how many, not an error.
- The document asks for every field, with `null` or `0` when there is no data (page 8).
- RVG01, a rejection rule, says that RIPS can only be validated if they follow the established structure ("Solo se podrá validar los RIPS si cumplen con la estructura establecida", page 130), and structure includes a minimum set of properties per object (page 3). The PDF does not list those properties. So a missing key may be a rejection, and here it stays a warning: we have not checked what the official validator does.
- `codigoVIDA` becomes mandatory when the IHCE system starts operating (C22, page 42).
- In `medicamentos` the PDF says that `codDiagnosticoPrincipalCIE11` is optional during the transition (M24, page 92); it does not say whether the key may be left out, so it still counts in the warning, which says so.
- For `vrDispensacion` the document asks for `0` when it does not apply (M28, page 100; S18, page 113); `null` also passes here, because its size is 0-15.
- In `medicamentos` there is a warning if `codDiagnosticoPrincipalCIE11` comes without its name (M25): the document makes the name mandatory when M24 is filled in (page 93).
- Fields outside the rules of the chosen version are ignored.
- A whole number written as `5000.0` or `5e3` is read as 5000 and is not an error; we have not checked whether the official validator accepts it written that way.
- Three examples that the Ministry still links as correct (medicines, other services and procedures, June 2026) give errors with 004, because their `idMIPRES` has 20 and 24 characters, and pass with `--rules res-948-2026`. We follow the PDF, which says that the document prevails when they differ (page 8).
- Two more examples from the Ministry give an error with both versions because of a slip in the example itself: the emergency one has the date `2026-0-22 23:21`, with a one-digit month that is zero, and the one for an invoice without a contract (`RIPS_ERT3000.JSON`) lacks the `registroSIRAS` key, which is in the field table (U12) and in the other examples.
- In `otrosServicios`, 004 asks for 20 characters in `numAutorizacion` when the "presupuesto máximo" pays (S02). The RIPS does not say who pays, so this is not checked.
- In fields that take `null`, including `numFactura`, invisible characters are not reported.

## Tests

```bash
bash tests/run.sh
```

## Want it set up in your practice?

If you invoice as a private physician in Colombia and want the electronic prescription and the RIPS ready without fighting the JSON, we install it for you: [open a request](https://github.com/mateopinto56-go/rips-948-validator/issues/new?labels=instalacion&title=Quiero%20instalarlo&utm_source=github&utm_campaign=rips-948-validator). Requests are public: do not include patient data or attach a real RIPS.
