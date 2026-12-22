# rips-948-validator

Validador de línea de comandos (Python 3.12, solo biblioteca estándar) para el **RIPS en JSON de una factura** según la Resolución 948 de 2026 del Ministerio de Salud y Protección Social de Colombia. Revisa la estructura antes de enviarla al validador oficial y te dice qué campo falla y dónde.

Las reglas son las de la primera versión del Documento Técnico 1 (29 de abril de 2026), la que viene con la resolución. El Ministerio ya publica la [versión 004](https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx) y este programa todavía no la sigue: puede marcar como error datos que la 004 admite (ver [Límites](#límites)).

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
7 error(es) [res-948-2026]
```

- Código de salida `0` si no hay errores (puede haber avisos), `1` si los hay, `2` si el archivo no se puede leer.
- `--json` entrega el resultado en JSON para usarlo desde otro programa: `valid`, `errors` y `warnings`. Es ASCII puro: una `ñ` sale como `\u00f1`.
- Los archivos de `examples/` son **sintéticos**: inventados; no salen de ninguna persona ni empresa. «Válido» quiere decir que pasa las comprobaciones de este programa, no que el validador oficial lo aprobaría.

## Qué revisa

Para la cabecera (`numDocumentoIdObligado`, `numFactura`, `tipoNota`, `numNota`), cada elemento de `usuarios[]` y cada servicio de `servicios` (`consultas`, `procedimientos`, `urgencias`, `hospitalizacion`, `recienNacidos`, `medicamentos`, `otrosServicios`):

- Campos presentes, incluidos los diagnósticos de egreso y de causa de muerte (los que admiten vacío pueden venir como `null`, que es lo que pide la norma; una cadena vacía `""` en los de tipo cadena da un aviso, no un error). Lo que falta por cubrir está en «Límites».
- `codMunicipioResidencia` y `codZonaTerritorialResidencia` con valor si el país de residencia es Colombia (`170`), y `registroSIRAS` con valor si `tipoUsuario` es `10` y `null` en los demás casos.
- Al menos un usuario, y al menos un registro de servicios por usuario (RVG03 y RVG07).
- Tipo: cadena entre comillas (`C`) o número sin comillas (`N`). Ningún número puede ser negativo, y `cantidadMedicamento`, `cantidadOS` y `diasTratamiento` deben ser mayores que cero. La excepción es `cantidadMedicamento` en una preparación magistral (`tipoMedicamento` `03`), donde la norma pide 0 en todos los principios activos menos el primero. `diasTratamiento` va en días completos: la norma pide aproximar hacia arriba, no usar fracciones (campo M15).
- Números sin decimales: `vrServicio` con `5000.50` da error, porque el Documento Técnico 1 (sección 1.5, pág. 6 y 7) solo admite decimales en los campos cuyo tamaño los trae. De los que revisa este programa, solo `concentracionMedicamento` (campo M10): hasta 10 cifras enteras y 14 decimales, contados como están escritos (`0.50` tiene 2).
- Ninguna cadena puede empezar ni terminar con espacios, ni estar hecha solo de espacios.
- Los campos de tipo cadena que no admiten `null` (y los que pasan a ser obligatorios por el país de residencia o el tipo de usuario) no pueden llevar caracteres invisibles, como el espacio de ancho cero (U+200B) (comprobación propia, no regla de la norma).
- Ninguna cadena puede llevar medio carácter Unicode, como `"\ud800"` suelto: no es texto válido.
- Tamaño según la columna «Tamaño» del Documento Técnico 1 (por ejemplo `codConsulta` = 6, `codPrestador` = 12). En `cantidadOS` y `numConsultasCPrenatal` la tabla da un solo número (5 y 2) y aquí se toma como máximo, porque la propia norma usa valores más cortos.
- Fecha `AAAA-MM-DD` (`fechaNacimiento` del usuario) y fecha-hora `AAAA-MM-DD HH:MM`, y que sean fechas reales.
- `consecutivo`: inicia en 1 y sube de uno en uno, sin repetidos, en `usuarios` y en cada arreglo de servicios.
- Un nombre de sección desconocido dentro de `servicios` (por ejemplo, mal escrito) se informa como error.

## Reglas por versión

Las reglas viven en un solo archivo por versión del anexo: [`rules/res-948-2026.json`](rules/res-948-2026.json). Si el Ministerio publica una nueva versión del documento técnico, se agrega otro archivo en `rules/` y se elige con `--rules NOMBRE`. Cada archivo cita su fuente.

## Fuente de la norma

- Resolución 948 de 2026 (Minsalud, 14 de mayo de 2026): reglamenta el RIPS como soporte de la factura electrónica de venta en salud y deroga las Resoluciones 2275 de 2023, 558 y 1884 de 2024. Texto oficial: <https://www.minsalud.gov.co/Normatividad_Nuevo/Resolucion%20No%2000948%20de%202026.pdf>
- Las reglas de este repositorio siguen el **Documento Técnico 1** incluido en ese PDF («Especificaciones técnicas de los campos de datos y las reglas de validación del RIPS como soporte de la FEV en salud», versión Lanzamiento, 29 de abril de 2026), sección 4 «Detalle de los datos de RIPS». El artículo 10 de la resolución indica que las actualizaciones se publican en <https://www.sispro.gov.co/central-financiamiento/Pages/facturacion-electronica.aspx>.
- **Qué se ha contrastado:** la revisión independiente de estas reglas solo pudo usar una copia de la versión 002 del Documento Técnico 1 publicada en Scribd, no el PDF oficial del Ministerio. En esa copia, `vrServicio` de consultas admite de 1 a 15 cifras; aquí, hasta 10. Las páginas anotadas en el archivo de reglas no se han confirmado en esa revisión. Después se han comparado con el PDF oficial los 29 campos numéricos (tipo, tamaño, decimales y página), y coinciden, también ese 10; los de tipo cadena, no. Antes de confiar en un resultado, compáralo con la versión vigente del documento.
- Resumen de la resolución (tercero): <https://www.cerlatam.com/normatividad/minsalud-resolucion-948-de-202614-may-2026/>
- Norma anterior, solo como referencia histórica: Resolución 2275 de 2023, Anexo Técnico 1.

## Límites

- Valida estructura, no es el validador oficial. Solo el Mecanismo Único de Validación del Ministerio genera el CUV.
- No revisa el contenido contra las tablas de referencia de SISPRO (tipos de documento, CIE-10/CIE-11, CUPS, códigos de habilitación) ni contra la factura electrónica XML.
- De las reglas `RVG`/`RVC` solo cubre `RVG03`, `RVG07` y, en parte, el tipo y el tamaño del dato (`RVG04`, `RVG05`). No aplica las demás ni suma valores.
- No comprueba que el primer principio activo de una preparación magistral traiga su cantidad.
- No comprueba que la causa de muerte venga informada cuando el paciente falleció.
- Los campos CIE-11, `codigoVIDA`, `vrDispensacion` y `numDocumentoIdentificacion` del recién nacido no se validan todavía. Los campos que no están en las reglas se ignoran.
- Un número entero escrito como `5000.0` o `5e3` se lee como 5000 y no da error. No se ha comprobado si el validador oficial lo acepta escrito así.
- Las versiones posteriores del Documento Técnico 1 no están incorporadas. Frente a la 004 (publicada el 15 de diciembre de 2026), este programa da error al menos en tres casos que esa versión admite: `registroSIRAS` informado cuando `tipoUsuario` es `14` (la 004 lo pide), `idMIPRES` de menos de 19 caracteres y `vrServicio` de consultas de más de 10 cifras.
- En los campos que admiten `null`, incluido `numFactura`, los caracteres invisibles no se informan.

## Pruebas

```bash
bash tests/run.sh
```

## ¿Lo quieres montado en tu consultorio?
Si facturas como médico particular y quieres la receta electrónica y el RIPS listos sin pelear con el JSON, te lo instalamos: [abre una solicitud](https://github.com/mateopinto56-go/rips-948-validator/issues/new?labels=instalacion&title=Quiero%20instalarlo&utm_source=github&utm_campaign=rips-948-validator).
