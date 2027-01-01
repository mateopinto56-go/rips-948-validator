# rips-948-validator

Validador de línea de comandos para el **RIPS en JSON de una factura** según la Resolución 948 de 2026 del Ministerio de Salud y Protección Social de Colombia. Te dice qué campo falla y dónde, antes de enviarla al validador oficial.

- Revisa la estructura, los códigos CUPS de consultas y procedimientos, los CIE-10, los de otras tablas de SISPRO ([aquí dice cuáles](#qué-revisa)) y las reglas que cruzan un dato con otro.
- El archivo no sale de tu equipo.
- Necesita Python 3.12 o más nuevo, solo biblioteca estándar; compruébalo con `python3 --version`.

![Una terminal: el validador lista los 7 errores del ejemplo inválido, cada uno con su campo, y da OK al ejemplo válido.](docs/demo.svg)

Las reglas son las de la **versión 004 del Documento Técnico 1**, que el Ministerio publicó en su [micrositio](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) el 15 de diciembre de 2026.

**Esto cambia lo que hace por defecto:** antes usaba las de la primera versión (29 de abril de 2026), la que viene con la resolución; ahora hay que pedirlas con `--rules res-948-2026`.

Si el archivo se pudo leer, la última línea de la salida dice con qué reglas se validó; con `--json` lo dice el campo `rules`.

English version: [README.en.md](README.en.md)

## Pruébalo en un minuto

```bash
git clone https://github.com/mateopinto56-go/rips-948-validator.git
cd rips-948-validator
python3 bin/rips-948-validator examples/invalido.sintetico.json
```

Salida (resumen):

```
$.usuarios[0].fechaNacimiento: formato invalido, se espera AAAA-MM-DD
$.usuarios[0].servicios.consultas[0].codPrestador: campo obligatorio ausente
$.usuarios[0].servicios.consultas[0].codConsulta: tamano 4 fuera de lo permitido (6)
7 error(es) [res-948-2026-v004]
```

`$` es el archivo y se cuenta desde 0: `usuarios[0]` es el primer usuario del archivo, que suele llevar `consecutivo` 1.

Con tu archivo:

```bash
python3 bin/rips-948-validator /ruta/a/tu-factura.json
```

Con [uv](https://docs.astral.sh/uv/) no hace falta clonar nada. Una sola orden, con tu archivo:

```bash
uvx --from git+https://github.com/mateopinto56-go/rips-948-validator rips-948-validator factura.json
```

- Código de salida `0` si no hay errores (puede haber avisos), `1` si los hay, `2` si el archivo no se puede leer o la orden está mal, por ejemplo con unas reglas que no existen.
- `--json` entrega el resultado en JSON para usarlo desde otro programa: `rules` (con qué reglas se validó), `valid`, `errors` y `warnings`. Es ASCII puro: una `ñ` sale como `\u00f1`.
- Los archivos de `examples/` son **sintéticos**: inventados; no salen de ninguna persona ni empresa. «Válido» quiere decir que pasa las comprobaciones de este programa, no que el validador oficial lo aprobaría.

## Un caso real

El ejemplo de urgencias que el Ministerio publica como correcto trae una fecha con el mes en cero, `2026-0-22 23:21`. A simple vista no se nota. El programa lo dice con su sitio:

```
$.usuarios[0].servicios.urgencias[0].fechaInicioAtencion: tamano 15 fuera de lo permitido (16)
1 error(es) [res-948-2026-v004]
```

## Lo que pagó el usuario

Cuatro campos tienen que decir lo mismo: la finalidad, el concepto de recaudo, el valor y la factura del pago. El programa los compara con la versión 004 de las reglas, la de por defecto. Una consulta de planificación familiar (`19`) con cuota moderadora (`02`) da:

```
$.usuarios[0].servicios.consultas[0].conceptoRecaudo: debe ser 05, no aplica, con valorPagoModerador en 0: la finalidad informada no lleva pago del usuario (RVC084)
```

| Si en el registro… | entonces… | Regla del documento |
|---|---|---|
| `conceptoRecaudo` es `02` (cuota moderadora) o `03` (pago compartido de un plan voluntario) | `valorPagoModerador` es 1 o más | RVC060, rechazo; en `otrosServicios` no se comprueba |
| `conceptoRecaudo` es `05` (no aplica) | `valorPagoModerador` es 0 | RVC061, rechazo; en `otrosServicios`, campo S14, aviso |
| `conceptoRecaudo` es `05` (no aplica) | `numFEVPagoModerador` es `null` | campos C20, P19, M22 y S15, aviso |
| la consulta tiene `finalidadTecnologiaSalud` `11`, `12`, `14`, `19` a `25` o `27` | `conceptoRecaudo` es `05` | RVC084, rechazo |
| `conceptoRecaudo` es `04` (anticipo) | va en la factura electrónica, no en el RIPS | RVC092, notificación: sale como aviso |

## Qué revisa

Para la cabecera (`numDocumentoIdObligado`, `numFactura`, `tipoNota`, `numNota`), cada elemento de `usuarios[]` y cada servicio de `servicios` (`consultas`, `procedimientos`, `urgencias`, `hospitalizacion`, `recienNacidos`, `medicamentos`, `otrosServicios`):

- Campos presentes, incluidos los diagnósticos de egreso y de causa de muerte (los que admiten vacío pueden venir como `null`, que es lo que pide la norma; una cadena vacía `""` en los de tipo cadena da un aviso, no un error). Lo que falta por cubrir está en «Límites».
- `codMunicipioResidencia` y `codZonaTerritorialResidencia` con valor si el país de residencia es Colombia (`170`). `registroSIRAS` debe ser `null` si `tipoUsuario` no es `10` ni `14`; si lo es y viene en `null` o vacío, sale un aviso (si la clave no está, es un error, como en cualquier campo), porque la 004 lo trata como notificación y no como rechazo (RVC095).
- Aviso si el tipo de documento es `SI` y el número no tiene 10 dígitos (campo U02), y si un procedimiento trae `idMIPRES` y su `numAutorizacion` no tiene los 20 caracteres de la prescripción (campo P04). El requisito es de la norma; dejarlo en aviso es criterio de este programa, porque el PDF no dice si es rechazo o notificación. El validador oficial puede rechazarlo.
- Los códigos y nombres CIE-11, `codigoVIDA` y `vrDispensacion` (57 campos, solo con la 004): si vienen, se revisan el tipo y el tamaño; si faltan, sale un solo aviso por archivo con cuántos son (ver «Límites»). En `medicamentos`, un aviso si hay `codDiagnosticoPrincipalCIE11` y no su nombre (campo M25, «obligatorio cuando el campo M24 es diligenciado»).
- `peso` del recién nacido entre 400 y 6000 gramos (RVC058).
- Al menos un usuario, y al menos un registro de servicios por usuario (RVG03 y RVG07).
- Tipo: cadena entre comillas (`C`) o número sin comillas (`N`). Ningún número puede ser negativo, y `cantidadMedicamento`, `cantidadOS` y `diasTratamiento` deben ser mayores que cero. La excepción es `cantidadMedicamento` en una preparación magistral (`tipoMedicamento` `03`), donde la norma pide 0 en todos los principios activos menos el primero. `diasTratamiento` va en días completos: la norma pide aproximar hacia arriba, no usar fracciones (campo M15).
- Números sin decimales, con las dos versiones: `vrServicio` con `5000.50` da error, porque el Documento Técnico 1 (sección 1.5, pág. 7 y 8 de la 004) solo admite decimales en los campos cuyo tamaño los trae. De los que revisa este programa, solo `concentracionMedicamento` (campo M10): hasta 10 cifras enteras y 14 decimales, contados como están escritos (`0.50` tiene 2).
- Ninguna cadena puede empezar ni terminar con espacios, ni estar hecha solo de espacios.
- Los campos de tipo cadena que no admiten `null` (y los que pasan a ser obligatorios por el país de residencia o el tipo de usuario) no pueden llevar caracteres invisibles, como el espacio de ancho cero (U+200B) (comprobación propia, no regla de la norma).
- Ninguna cadena puede llevar medio carácter Unicode, como `"\ud800"` suelto: no es texto válido.
- Tamaño según la columna «Tamaño» del Documento Técnico 1 (por ejemplo `codConsulta` = 6, `codPrestador` = 12). En `cantidadOS` y `numConsultasCPrenatal` la tabla da un solo número (5 y 2) y aquí se toma como máximo, porque la propia norma usa valores más cortos.
- Fecha `AAAA-MM-DD` (`fechaNacimiento` del usuario) y fecha-hora `AAAA-MM-DD HH:MM`, y que sean fechas reales.
- `consecutivo`: inicia en 1 y sube de uno en uno, sin repetidos, en `usuarios` y en cada arreglo de servicios.
- Con la 004, que los códigos de estos campos existan en su **tabla de SISPRO**: CUPS de consultas y procedimientos (RVC096, de rechazo), CIE-10, tipo de documento, tipo de usuario, sexo, país, municipio, zona, incapacidad, modalidad, grupo y servicio, finalidad, causa, vía de ingreso, destino al egreso, tipo de diagnóstico, de medicamento y de otros servicios, concepto de recaudo y tipo de nota.
- Que la tabla admita el código **en ese servicio**. De las 34 finalidades, 17 existen pero no valen en una consulta: `14`, `26` y de la `28` a la `42`, como `32`, promoción de la alimentación saludable. En procedimientos no vale la `21`; en urgencias y hospitalización, las causas `40` y `41`; en hospitalización, las vías de ingreso `01` y `04`. El mensaje dice cuáles valen.
- Un código que sigue en la tabla pero sin habilitar da un aviso.
- La copia de las tablas va en [`rules/tablas-sispro.json`](rules/tablas-sispro.json) con su fecha, que sale en el mensaje cuando un código no está en su tabla o está sin habilitar.
- Con la 004, 28 reglas que comparan datos entre sí o con la fecha de hoy (`RVG12`, `RVG13`, `RVC006`, `RVC007`, `RVC013`, `RVC038` a `RVC043`, `RVC045`, `RVC046`, `RVC050`, `RVC057`, `RVC060`, `RVC061`, `RVC066`, `RVC079` a `RVC081`, `RVC084`, `RVC086` a `RVC089`, `RVC094` y `RVC097`): atenciones antes de nacer o en el futuro, egresos antes del ingreso, diagnósticos repetidos, usuarios repetidos, documento que no corresponde a la edad, causa de muerte sin informar cuando el paciente falleció (RVC042), dispositivo, insumo o servicio complementario sin la persona que lo ordenó (RVC050), y otras. Las que la norma trata como notificación salen como aviso. El número de la regla va en el mensaje.
- Un nombre de sección desconocido dentro de `servicios` (por ejemplo, mal escrito) se informa como error.

## Reglas por versión

Las reglas viven en un solo archivo por versión del anexo y se eligen con `--rules NOMBRE`. Cada archivo cita la página de donde sale cada regla.

| Archivo | Versión del Documento Técnico 1 |
|---|---|
| [`rules/res-948-2026-v004.json`](rules/res-948-2026-v004.json) (por defecto) | 004, 15 de diciembre de 2026 |
| [`rules/res-948-2026.json`](rules/res-948-2026.json) | la primera, 29 de abril de 2026 |

Lo que cambia en este programa entre una y otra:

| Campo | Primera versión | Versión 004 |
|---|---|---|
| `vrServicio` de consultas (C17) | hasta 10 cifras, admite `null` | de 1 a 15 cifras, sin `null` |
| `idMIPRES` (P03, M03, S03) | `null` o de 19 a 25 caracteres | `null` o de 1 a 19 |
| `numAutorizacion` de procedimientos (P04) | hasta 30 caracteres | igual, y 20 si hay `idMIPRES` (aviso) |
| `registroSIRAS` (U12) | solo para `tipoUsuario` `10` | para `10` y `14` |
| `registroSIRAS` en `null` o vacío (RVC095) | error | aviso |
| Número de documento de tipo `SI` (U02) | sin regla propia | 10 dígitos (aviso) |
| `peso` del recién nacido (N08, RVC058) | de 500 a 5000 g, este programa no lo comprueba | de 400 a 6000 g |
| Tablas de SISPRO y reglas entre campos | este programa no las comprueba | se comprueban |
| CIE-11, `codigoVIDA` y `vrDispensacion` | existen, este programa no los comprueba | se comprueban si vienen; si faltan, un aviso |

## Fuente de la norma

- Resolución 948 de 2026 (Minsalud, 14 de mayo de 2026): reglamenta el RIPS como soporte de la factura electrónica de venta en salud y deroga las Resoluciones 2275 de 2023, 558 y 1884 de 2024. Texto oficial: <https://www.minsalud.gov.co/Normatividad_Nuevo/Resolucion%20No%2000948%20de%202026.pdf>
- Las reglas por defecto siguen el **Documento Técnico 1, versión 004** («Especificaciones técnicas de los campos de datos y las reglas de validación del RIPS como soporte de la FEV en salud»), secciones 4, 5 y 6: <https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/campos-datos-validacion-rips-fev-doc-tec1-v04-nov2026.pdf>. La portada del PDF dice noviembre de 2026 y el [micrositio](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) lo da como publicado el 15 de diciembre de 2026.
- **Desde cuándo se aplica:** el PDF no trae fecha de entrada en aplicación, aunque el artículo 10 de la resolución la pide. El micrositio anuncia para el 9 de diciembre de 2026 una versión del validador oficial que ya usa varios de estos cambios (SIRAS para `10` y `14`, documento `SI`). Por eso la 004 es la opción por defecto.
- La primera versión viene en el PDF de la resolución (versión Lanzamiento, 29 de abril de 2026).
- **Qué se ha contrastado:** las tablas de campos (sección 4) y de reglas (secciones 5 y 6) de los dos PDF del Ministerio, campo a campo. No se ha comparado con el validador oficial en marcha.
- Resumen de la resolución (tercero): <https://www.cerlatam.com/normatividad/minsalud-resolucion-948-de-202614-may-2026/>
- Norma anterior, solo como referencia histórica: Resolución 2275 de 2023, Anexo Técnico 1.

## Límites

- No es el validador oficial. Solo el Mecanismo Único de Validación del Ministerio genera el CUV.
- Las tablas de SISPRO son una copia del 24 de diciembre de 2026. Si el Ministerio habilita un código después, aquí saldrá como error hasta actualizar la copia. Solo se buscan los campos nombrados en «Qué revisa». No se buscan, por ejemplo, los CIE-11, `codPrestador`, `codTecnologiaSalud`, `unidadMedida`, `formaFarmaceutica` ni `unidadMinDispensa`.
- Un código que no está en su tabla, o que la tabla no admite en ese servicio, da error. Que lo sea en las tablas que no son CUPS es criterio de este programa: el documento manda mirar la columna del servicio (campos C08, P10, R03, H02 y H05) y rechaza el contenido que no corresponde (RVG06), pero no nombra cada caso.
- Las columnas por servicio se leyeron el 31 de diciembre de 2026. La [base de conocimiento](https://www.minsalud.gov.co/sites/rid/Lists/BibliotecaDigital/RIDE/DE/OT/base-conocimiento-fevrips.zip) de la mesa de ayuda del Ministerio (preguntas 102, 106 y 107) confirma que las finalidades marcadas «Consultas = NO» no se usan en consultas.
- Con cuota moderadora (`02`) y valor 0, el programa no dice nada si otro procedimiento, medicamento u otro servicio de ese usuario trae el valor: el documento pide ponerlo en uno solo de los registros de la orden (P18, M21 y S14), y el RIPS no dice cuáles son de la misma orden. Tampoco lo dice en una nota crédito (`NC`), donde ese valor va siempre en 0 (M21).
- `RVC060` y `RVC061` nombran los campos C19, P18 y M21, no el de `otrosServicios` (S14). Por eso ahí no se comprueba la primera, y la segunda da un aviso.
- `RVC060` habla de «bono o vale de plan voluntario». La tabla `conceptoRecaudo` no trae ese nombre; su único concepto de planes voluntarios es `03`, y así se lee aquí.
- El ejemplo de consultas del propio documento (pág. 42) trae la finalidad `11` con cuota moderadora, y `RVC084` la rechaza. Aquí se sigue la regla.
- Un código CUPS que sigue en la tabla sin habilitar da un aviso; el validador oficial puede rechazarlo.
- Un código de MIPRES en `codProcedimiento` da error, porque ese campo se busca en la tabla CUPS.
- No compara nada con la factura electrónica XML.
- De las reglas `RVG`/`RVC` solo cubre las nombradas arriba (`RVC095`, sin cruzarla con la cobertura, y `RVC096`, solo en consultas y procedimientos) y, en parte, el tipo y el tamaño del dato (`RVG04`, `RVG05`). No aplica las demás ni suma valores.
- No comprueba que el primer principio activo de una preparación magistral traiga su cantidad.
- De los 192 campos de la 004 revisa 191. Falta `numDocumentoIdentificacion` del recién nacido (N03): la tabla dice que es un número (pág. 82; las páginas son las del visor, porque el PDF no las numera), pero los ejemplos del mismo PDF (págs. 89, 122 y 127) y del Ministerio lo traen entre comillas. El programa no dice nada de este campo, venga escrito como venga.
- Si falta la clave de un campo CIE-11, `codigoVIDA` o `vrDispensacion`, da un aviso y no un error.
- La norma pide informar todos los campos, con `null` o `0` cuando no hay dato (pág. 8).
- `RVG01`, que es de rechazo, dice «Solo se podrá validar los RIPS si cumplen con la estructura establecida» (pág. 130), y la estructura incluye un «requerimiento mínimo de propiedades por objeto» (pág. 3). El PDF no dice cuáles son esas propiedades. Por eso una clave ausente puede ser rechazo, y aquí queda en aviso: no se ha comprobado qué hace el validador oficial.
- `codigoVIDA` será obligatorio cuando entre en operación el sistema IHCE (C22, pág. 42).
- En `medicamentos`, el PDF dice que `codDiagnosticoPrincipalCIE11` es opcional «durante la transición de la norma» (M24, pág. 92); no aclara si se puede omitir la clave, así que aquí también cuenta en el aviso, que lo dice.
- En `vrDispensacion` la norma pide `0` si no aplica (M28, pág. 100; S18, pág. 113); aquí también pasa `null`, porque el tamaño es 0-15.
- Los campos que no están en las reglas, o que no están en las de la versión elegida, se ignoran.
- Un número entero escrito como `5000.0` o `5e3` se lee como 5000 y no da error. No se ha comprobado si el validador oficial lo acepta escrito así.
- Tres ejemplos que el Ministerio enlaza todavía como correctos (medicamentos, otros servicios y procedimientos, de junio de 2026) dan error con la 004, porque traen `idMIPRES` de 20 y 24 caracteres, y pasan con `--rules res-948-2026`. Aquí se sigue el PDF, que dice que ante una diferencia prevalece el documento (pág. 8).
- Otros dos ejemplos del Ministerio dan error con las dos versiones, por un descuido en el propio ejemplo. El de urgencias trae la fecha `2026-0-22 23:21`, con el mes en una sola cifra y en cero. El de factura sin contrato (`RIPS_ERT3000.JSON`) no trae la clave `registroSIRAS`, que está en la tabla de campos (U12) y en los demás ejemplos.
- En `otrosServicios`, la 004 pide 20 caracteres en `numAutorizacion` cuando paga el presupuesto máximo (S02). El RIPS no dice quién paga, así que no se comprueba.
- En los campos que admiten `null`, incluido `numFactura`, los caracteres invisibles no se informan.

## Pruebas

```bash
bash tests/run.sh
```

## ¿Lo quieres montado en tu consultorio?
Si facturas como médico particular y quieres la receta electrónica y el RIPS listos sin pelear con el JSON, te lo instalamos: [abre una solicitud](https://github.com/mateopinto56-go/rips-948-validator/issues/new?labels=instalacion&title=Quiero%20instalarlo&utm_source=github&utm_campaign=rips-948-validator). Las solicitudes son públicas: no incluyas datos de pacientes ni adjuntes un RIPS real.
