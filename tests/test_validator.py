import json, os, re, shutil, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin" / "rips-948-validator"
EX = ROOT / "examples"
FIRST = ("--rules", "res-948-2026")  # Documento Técnico 1, first version (29 April 2026); the default is version 004

def run(*a, env=None):
    return subprocess.run(["python3", str(BIN), *map(str, a)], capture_output=True, encoding="latin-1" if env else None, text=True, env=env)

def run_text(text, *a, encoding="utf-8", env=None):
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "rips.json"
        f.write_text(text, encoding=encoding)
        return run(f, *a, env=env)

class Validator(unittest.TestCase):
    def test_valid_example(self):
        r = run(EX / "valido.sintetico.json")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("OK", r.stdout)

    def test_invalid_example_reports_paths(self):
        r = run(EX / "invalido.sintetico.json")
        self.assertEqual(r.returncode, 1)
        for p in ("$.numDocumentoIdObligado", "$.usuarios[0].fechaNacimiento",
                  "consultas[0].codPrestador", "consultas[0].fechaInicioAtencion",
                  "consultas[0].codConsulta", "consultas[0].vrServicio", "consecutivo"):
            self.assertIn(p, r.stdout)

    def test_json_output(self):
        r = run(EX / "invalido.sintetico.json", "--json")
        out = json.loads(r.stdout)
        self.assertFalse(out["valid"])
        self.assertEqual(out["rules"], "res-948-2026-v004")
        self.assertEqual(len(out["errors"]), 7)

    def test_dates_with_spaces_or_wide_digits_are_errors(self):
        import runpy
        check = runpy.run_path(str(Path(__file__).resolve().parent.parent / "bin" / "rips-948-validator"))["check_value"]
        for value, spec in (("2026-01- 5", "C:10@d"), ("\uff12\uff10\uff12\uff16-01-05", "C:10@d"),
                            ("2026-1-5  09:30", "C:16@dt"), ("2026-01-05\n09:30", "C:16@dt")):
            self.assertIsNotNone(check(value, spec), repr(value))
        self.assertIsNone(check("2026-01-05 09:30", "C:16@dt"))

    def test_rules_that_compare_values_with_each_other_or_with_today(self):
        """Each rule: a change that breaks it, and the nearest one that does not. All data is invented."""
        stay = {"codPrestador": "110000000001", "fechaInicioAtencion": "2026-06-10 09:30", "fechaEgreso": "2026-06-11 09:30",
                "codDiagnosticoPrincipalE": "K359", "codDiagnosticoRelacionadoE1": None, "codDiagnosticoRelacionadoE2": None,
                "codDiagnosticoRelacionadoE3": None}
        born = {"fechaNacimiento": "2026-06-10 09:30", "fechaEgreso": "2026-06-11 09:30"}
        line = {"fechaDispensAdmon": "2026-06-10 09:30", "codTecnologiaSalud": "19900001-1", "tipoMedicamento": "01",
                "codDiagnosticoPrincipal": "K359", "cantidadMedicamento": 3, "vrUnitMedicamento": 500, "vrServicio": 1500}
        other = {"fechaSuministroTecnologia": "2026-06-10 09:30", "tipoOS": "01", "nomTecnologiaSalud": "Invento"}
        visit, act = self.consulta(), {"fechaInicioAtencion": "2026-06-10 09:30", "codDiagnosticoPrincipal": "K359"}
        far, before = "2999-01-01 00:00", "1990-01-14 23:59"  # the user was born on 1990-01-15
        cases = [
            ("RVC013", "consultas", visit, {"fechaInicioAtencion": far}, {}),
            ("RVC013", "procedimientos", act, {"fechaInicioAtencion": far}, {}),
            ("RVC013", "medicamentos", line, {"fechaDispensAdmon": far}, {}),
            ("RVC013", "otrosServicios", other, {"fechaSuministroTecnologia": far}, {}),
            ("RVC079", "consultas", visit, {"fechaInicioAtencion": before}, {"fechaInicioAtencion": "1990-01-15 00:00"}),
            ("RVC079", "procedimientos", act, {"fechaInicioAtencion": before}, {"fechaInicioAtencion": "1990-01-15 00:00"}),
            ("RVC079", "medicamentos", line, {"fechaDispensAdmon": before}, {"fechaDispensAdmon": "1990-01-15 00:00"}),
            ("RVC079", "otrosServicios", other, {"fechaSuministroTecnologia": before}, {"fechaSuministroTecnologia": "1990-01-15 00:00"}),
            ("RVC086", "consultas", visit, {"codDiagnosticoRelacionado2": "Z000"}, {"codDiagnosticoRelacionado2": "Z001"}),
            ("RVC086", "procedimientos", act, {"codDiagnosticoRelacionado": "K359"}, {"codDiagnosticoRelacionado": "K358"}),
            ("RVC086", "medicamentos", line, {"codDiagnosticoRelacionado": "K359"}, {"codDiagnosticoRelacionado": "K358"}),
            ("RVC087", "consultas", visit, {"codDiagnosticoRelacionado1": "I10X", "codDiagnosticoRelacionado3": "I10X"},
             {"codDiagnosticoRelacionado1": "I10X", "codDiagnosticoRelacionado3": "E119"}),
            ("RVC094", "medicamentos", line, {"vrServicio": 1501}, {}),
            ("RVC094", "medicamentos", line, {"cantidadMedicamento": 2}, {"cantidadMedicamento": 2, "tipoMedicamento": "03"}),
            ("RVC094", "medicamentos", line, {"vrUnitMedicamento": 1}, {"vrServicio": 0}),
            ("RVC066", "otrosServicios", other, {"nomTecnologiaSalud": None}, {"nomTecnologiaSalud": None, "tipoOS": "04"}),
            ("RVC045", "recienNacidos", born, {"fechaNacimiento": far}, {}),
            ("RVC046", "recienNacidos", born, {"fechaEgreso": "2026-06-10 09:29"}, {"fechaEgreso": "2026-06-10 09:30"}),
            ("RVC043", "recienNacidos", born, {"fechaEgreso": far}, {}),
            ("RVC080", "recienNacidos", born, {"fechaEgreso": before}, {}),
            ("RVC057", "recienNacidos", born, {"edadGestacional": 19}, {"edadGestacional": 20}),
            ("RVC057", "recienNacidos", born, {"edadGestacional": 47}, {"edadGestacional": 46}),
            ("RVC097", "recienNacidos", born, {"numConsultasCPrenatal": 16}, {"numConsultasCPrenatal": 15}),
            ("RVC040", "urgencias", stay, {"fechaEgreso": "2026-06-12 09:31"}, {"fechaEgreso": "2026-06-12 09:30"}),
            ("RVC041", "hospitalizacion", stay, {"fechaEgreso": "2026-06-10 15:29"}, {"fechaEgreso": "2026-06-10 15:30"}),
            ("RVC041", "hospitalizacion", stay, {"fechaEgreso": "2026-06-10 09:30"}, {"fechaEgreso": "2026-06-10 15:30"}),  # it ends when it starts
        ]
        unpaid = {"conceptoRecaudo": "05", "valorPagoModerador": 0, "numFEVPagoModerador": None}
        for section, base, value, invoice in (("consultas", visit, "RVC061", "campo C20"), ("procedimientos", act, "RVC061", "campo P19"),
                                              ("medicamentos", line, "RVC061", "campo M22"), ("otrosServicios", other, "campo S14", "campo S15")):
            base = {**base, **unpaid}
            cases += [
                (value, section, base, {"valorPagoModerador": 5000}, {"valorPagoModerador": 5000, "conceptoRecaudo": "02"}),
                (invoice, section, base, {"numFEVPagoModerador": "SINT2"}, {"numFEVPagoModerador": "SINT2", "valorPagoModerador": 1, "conceptoRecaudo": "01"}),
            ]
            if section != "otrosServicios":  # RVC060 does not name S14
                cases += [("RVC060", section, base, {"conceptoRecaudo": c}, {"conceptoRecaudo": c, "valorPagoModerador": 1}) for c in ("02", "03")]
                cases.append(("RVC060", section, base, {"conceptoRecaudo": "02"}, {"conceptoRecaudo": "01"}))
        for purpose in ("11", "12", "14", "19", "20", "21", "22", "23", "24", "25", "27"):  # the eleven that RVC084 names
            cases.append(("RVC084", "consultas", visit, {"finalidadTecnologiaSalud": purpose, "conceptoRecaudo": "02", "valorPagoModerador": 5000},
                          {"finalidadTecnologiaSalud": purpose}))
        for section, base in (("urgencias", stay), ("hospitalizacion", stay), ("recienNacidos", born)):
            for empty in (None, ""):
                cases.append(("RVC042", section, {**base, "condicionDestinoUsuarioEgreso": "02"}, {"codDiagnosticoCausaMuerte": empty}, {"codDiagnosticoCausaMuerte": "K359"}))
            cases.append(("RVC042", section, {**base, "codDiagnosticoCausaMuerte": None}, {"condicionDestinoUsuarioEgreso": "02"}, {"condicionDestinoUsuarioEgreso": "01"}))
        for kind in ("01", "04"):
            for field in ("tipoDocumentoIdentificacion", "numDocumentoIdentificacion"):
                cases.append(("RVC050", "otrosServicios", other, {"tipoOS": kind, field: None}, {"tipoOS": "03", field: None}))
        for section in ("urgencias", "hospitalizacion"):
            cases += [
                ("RVC038", section, stay, {"fechaInicioAtencion": far}, {}),
                ("RVC039", section, stay, {"fechaEgreso": "2026-06-10 09:29"}, {}),
                ("RVC043", section, stay, {"fechaEgreso": far}, {}),
                ("RVC080", section, stay, {"fechaEgreso": before}, {}),
                ("RVC081", section, stay, {"fechaInicioAtencion": before}, {}),
                ("RVC088", section, stay, {"codDiagnosticoRelacionadoE3": "K359"}, {"codDiagnosticoRelacionadoE3": "K358"}),
                ("RVC089", section, stay, {"codDiagnosticoRelacionadoE1": "I10X", "codDiagnosticoRelacionadoE2": "I10X"}, {"codDiagnosticoRelacionadoE1": "I10X"}),
            ]
        rules = json.loads((ROOT / "rules" / "res-948-2026-v004.json").read_text(encoding="utf-8"))
        notices = {"RVC007", "RVC040", "RVC041", "RVC094", "RVC097", "RVG13"}  # from the PDF, not from the rules file: a changed level must fail
        self.assertEqual({r[0] for rows in rules["cruces"].values() for r in rows if r[1] == "N"}, notices)
        unsaid = {"campo C20", "campo P19", "campo M22", "campo S14", "campo S15"}  # the PDF asks for it without a rule, so without a level
        self.assertEqual({r[0] for rows in rules["cruces"].values() for r in rows if r[1] == "A"}, unsaid)
        for rule, section, base, bad, good in cases:
            with self.subTest(rule=rule, section=section, bad=bad):
                found = [x for x in self.check({section: [{**base, **bad}]}).splitlines() if rule in x]
                self.assertEqual(len(found), 1, found)
                self.assertEqual(": aviso: " in found[0], rule in notices | unsaid)
                self.assertEqual("puede ser rechazo" in found[0], rule in unsaid)
                self.assertIn(f"{section}[0].", found[0])
                self.assertNotIn(rule, self.check({section: [{**base, **good}]}))
                self.assertNotIn(rule, self.check({section: [{**base, **bad}]}, *FIRST))
        tested = {c[0] for c in cases} | {"RVC006", "RVC007", "RVG12", "RVG13"}
        self.assertEqual({r[0] for rows in rules["cruces"].values() for r in rows}, tested)
        self.assertEqual(set(rules["fuente_cruces"]), tested)
        self.assertIn("fechaNacimiento: es posterior a la fecha y hora de hoy en Colombia (RVC006)",
                      self.check({"consultas": [visit]}, fechaNacimiento="2999-01-01"))

    def test_repeated_users_and_medicines(self):
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        a, b = d["usuarios"]
        d["usuarios"] = [a, {**a, "consecutivo": 2, "servicios": b["servicios"]}]
        self.assertIn("$.usuarios[1].numDocumentoIdentificacion: usuario repetido, con los mismos datos que $.usuarios[0] (RVG12)", self.errors(d))
        d["usuarios"][1]["tipoUsuario"] = "04"
        self.assertNotIn("RVG12", self.errors(d))
        line = {"fechaDispensAdmon": "2026-06-10 09:30", "codTecnologiaSalud": "19900001-1"}
        self.assertIn("medicamentos[1].codTecnologiaSalud: aviso: mismo codigo, fecha y hora que $.usuarios[0].servicios.medicamentos[0] (RVG13, notificacion)",
                      self.check({"medicamentos": [line, line]}))
        self.assertNotIn("RVG13", self.check({"medicamentos": [line, {**line, "fechaDispensAdmon": "2026-06-10 09:31"}]}))
        self.assertNotIn("RVG13", self.check({"medicamentos": [{**line, "codTecnologiaSalud": None}] * 2}))

    def test_v004_one_payment_for_an_order_of_several_items(self):
        """RVC060 asks for a value, but the payment of an order goes in one of its items and the others carry 0 (fields P18, M21 and S14)."""
        def out(kind=None, **services):
            d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
            d["tipoNota"] = kind
            d["usuarios"][0]["servicios"] = services
            return [x.split(": ")[0] for x in self.errors(d).splitlines() if "RVC060" in x]
        paid, zero = ({"conceptoRecaudo": "02", "valorPagoModerador": v} for v in (5000, 0))
        path = "$.usuarios[0].servicios."
        self.assertEqual(out(medicamentos=[zero, zero]), [f"{path}medicamentos[{i}].valorPagoModerador" for i in (0, 1)])
        self.assertEqual(out(medicamentos=[zero, paid, zero]), [])
        for section in ("procedimientos", "otrosServicios"):
            self.assertEqual(out(medicamentos=[zero], **{section: [paid]}), [])
        shared, none = ({**x, "conceptoRecaudo": "03"} for x in (paid, zero))  # the document says it only of the cuota moderadora, 02
        for items, wrong in (([zero, shared], 0), ([paid, none], 1), ([shared, none], 1)):
            self.assertEqual(out(medicamentos=items), [f"{path}medicamentos[{wrong}].valorPagoModerador"])
        self.assertEqual(out(consultas=[zero], medicamentos=[paid]), [f"{path}consultas[0].valorPagoModerador"])  # a visit has its own payment
        self.assertEqual(out(consultas=[paid], medicamentos=[zero]), [f"{path}medicamentos[0].valorPagoModerador"])
        self.assertEqual(out(consultas=[paid, zero]), [f"{path}consultas[1].valorPagoModerador"])
        for kind, count in (("NC", 0), ("ND", 2), ("NA", 2)):  # in a credit note the payments are always 0 (field M21)
            self.assertEqual(len(out(kind, consultas=[zero], medicamentos=[zero])), count, kind)
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        for u, item in zip(d["usuarios"], (paid, zero)):
            u["servicios"] = {"medicamentos": [item]}
        self.assertIn("$.usuarios[1].servicios.medicamentos[0].valorPagoModerador: debe ser 1 o mas", self.errors(d))  # nor does another person pay

    def test_v004_eleven_purposes_take_no_payment(self):  # RVC084 names eleven of the 34
        codes = [f"{c}" for c in range(11, 45)]
        out = self.check({"consultas": [{"finalidadTecnologiaSalud": c, "conceptoRecaudo": "02", "valorPagoModerador": 5000} for c in codes]})
        said = [c for i, c in enumerate(codes) if f"consultas[{i}].conceptoRecaudo: debe ser 05, no aplica" in out]
        self.assertEqual(said, ["11", "12", "14", "19", "20", "21", "22", "23", "24", "25", "27"])

    def test_v004_an_empty_payment_field_is_reported_once(self):
        for field, value in (("valorPagoModerador", None), ("numFEVPagoModerador", ""), ("numFEVPagoModerador", None)):
            out = self.check({"consultas": [self.consulta(**{field: value})]})
            self.assertEqual(out.count(f"{field}: "), int((field, value) != ("numFEVPagoModerador", None)), out)
            self.assertNotIn("conceptoRecaudo es 05", out)

    def test_v004_advance_payment_is_a_notice(self):  # RVC092
        said = "conceptoRecaudo: aviso: 04, anticipo, va solo en la factura electronica y no en el RIPS (RVC092, notificacion)"
        visit = {"consultas": [self.consulta(conceptoRecaudo="04", valorPagoModerador=5000)]}
        self.assertIn(said, self.check(visit))
        self.assertIn("OK", self.check(visit))
        self.assertNotIn("RVC092", self.check(visit, *FIRST))
        for section in ("consultas", "procedimientos", "medicamentos", "otrosServicios"):
            for concept, times in (("04", 1), ("01", 0), ("05", 0), (None, 0)):
                self.assertEqual(self.check({section: [{"conceptoRecaudo": concept}]}).count(f"{section}[0].{said}"), times, (section, concept))

    def test_v004_codes_that_a_table_keeps_for_other_services(self):
        """The table has the code, but its column for this service says NO (fields C08, P10, R03, H05 and H02). Copied from the pages of SISPRO on 31 December 2026."""
        for section, field, codes, wrong in (
                ("consultas", "finalidadTecnologiaSalud", range(11, 45), {14, 26, *range(28, 43)}),
                ("procedimientos", "finalidadTecnologiaSalud", range(11, 45), {21}),
                ("consultas", "causaMotivoAtencion", range(21, 50), set()),
                ("urgencias", "causaMotivoAtencion", range(21, 50), {40, 41}),
                ("hospitalizacion", "causaMotivoAtencion", range(21, 50), {40, 41}),
                ("procedimientos", "viaIngresoServicioSalud", range(1, 15), set()),
                ("hospitalizacion", "viaIngresoServicioSalud", range(1, 15), {1, 4})):
            out = self.check({section: [{field: f"{c:02}"} for c in codes]})
            right = ", ".join(f"{c:02}" for c in codes if c not in wrong)
            for i, c in enumerate(codes):
                with self.subTest(section=section, field=field, code=c):
                    self.assertEqual(f"{section}[{i}].{field}: la tabla " in out, c in wrong)
            self.assertEqual(out.count(f" de SISPRO no admite este codigo en {section}; admite {right}\n"), len(wrong))
        visit = {"consultas": [self.consulta(finalidadTecnologiaSalud="32")]}
        self.assertIn("1 error(es)", self.check(visit))
        self.assertIn("OK", self.check(visit, *FIRST))

    def test_cross_rules_do_not_crash_on_odd_values(self):
        for value in (None, True, [], {}, "", "x", -1, 1.5, "2026-02-30 10:00", "\ud800"):
            for section, names in {"consultas": ("fechaInicioAtencion", "codDiagnosticoPrincipal", "codDiagnosticoRelacionado1",
                                                 "finalidadTecnologiaSalud", "conceptoRecaudo", "valorPagoModerador", "numFEVPagoModerador"),
                                   "medicamentos": ("cantidadMedicamento", "vrUnitMedicamento", "vrServicio", "codTecnologiaSalud", "tipoMedicamento",
                                                    "conceptoRecaudo", "valorPagoModerador"),
                                   "hospitalizacion": ("fechaEgreso", "codDiagnosticoRelacionadoE1"), "recienNacidos": ("edadGestacional", "fechaNacimiento"),
                                   "otrosServicios": ("tipoOS", "nomTecnologiaSalud")}.items():
                item = dict.fromkeys(names, value)
                self.assertIn("error(es)", self.check({section: [item, item, value]}, fechaNacimiento=value))

    def test_unreadable_input(self):
        r = run("no-existe.json")
        self.assertEqual((r.returncode, r.stderr), (2, "error: no-existe.json: el archivo no existe\n"))
        for text, encoding, why in (("", "utf-8", "el archivo no tiene nada"), (" \n", "utf-8", "el archivo no tiene nada"),
                                    ('{\n  "a": 1,\n}', "utf-8", "no es JSON; el fallo empieza en la fila"),
                                    ('{"a": "\u00f1"}', "latin-1", "el archivo no viene en UTF-8"),
                                    ('{"a": ' + "9" * 5000 + "}", "utf-8", "hay un numero de mas de 4.000 cifras"),
                                    ('{"a": 1, "a": 2}', "utf-8", "clave repetida en el JSON: 'a'")):
            r = run_text(text, encoding=encoding)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("rips.json: " + why, r.stderr)

    def test_what_is_not_a_file_is_said_in_spanish(self):
        for path, why in ((EX, "es una carpeta, no un archivo"), (EX / "valido.sintetico.json" / "x", "el archivo no existe"), ("a" * 300, "no se puede leer")):
            r = run(path)
            self.assertEqual((r.returncode, r.stderr), (2, f"error: {path}: {why}\n"))

    @unittest.skipIf(os.geteuid() == 0, "root can read anything")
    def test_a_file_without_permission(self):
        with tempfile.NamedTemporaryFile(suffix=".json") as f:
            os.chmod(f.name, 0)
            r = run(f.name)
        self.assertEqual((r.returncode, r.stderr), (2, f"error: {f.name}: no hay permiso para leerlo\n"))

    def test_broken_rules_are_not_the_fault_of_the_file(self):
        default = "res-948-2026-v004"
        with tempfile.TemporaryDirectory() as d:
            for name in ("bin", "rules"):
                shutil.copytree(ROOT / name, Path(d) / name)
            for name in ("tablas-sispro", default):
                for spoil in (lambda p: p.write_text("{"), lambda p: p.write_text("{}"), lambda p: p.write_text("[]"), lambda p: p.unlink()):
                    spoil(Path(d) / "rules" / f"{name}.json")
                    r = subprocess.run([sys.executable, Path(d) / "bin" / "rips-948-validator", EX / "valido.sintetico.json"], capture_output=True, text=True)
                    self.assertEqual((r.returncode, r.stdout), (2, ""))
                    if name == default and not (Path(d) / "rules" / f"{name}.json").exists():
                        self.assertIn(f"error: no existen las reglas {default}; hay:", r.stderr)
                    else:
                        self.assertEqual(r.stderr, f"error: no se pueden usar las reglas {default}: {name}.json falta, no se deja leer o esta incompleto; descarga el programa otra vez\n")

    def test_rules_without_one_of_their_parts(self):
        """Without a part, a wrong code could pass as right: the program stops. Only what documents the rules can be missing."""
        notes = {"fuente", "formato", "fuente_campos", "fuente_cruces"}
        with tempfile.TemporaryDirectory() as d:
            for name in ("bin", "rules"):
                shutil.copytree(ROOT / name, Path(d) / name)
            for name, inner, rules in (("res-948-2026-v004", "servicios", "res-948-2026-v004"), ("res-948-2026", "servicios", "res-948-2026"), ("tablas-sispro", "tablas", "res-948-2026-v004")):
                path = Path(d) / "rules" / f"{name}.json"
                whole = path.read_text(encoding="utf-8")
                parts = [(k,) for k in json.loads(whole)] + [(inner, k) for k in list(json.loads(whole)[inner])[-2:]]
                for part in parts:
                    broken = json.loads(whole)
                    del (broken if len(part) == 1 else broken[inner])[part[-1]]
                    path.write_text(json.dumps(broken), encoding="utf-8")
                    r = subprocess.run([sys.executable, Path(d) / "bin" / "rips-948-validator", EX / "valido.sintetico.json", "--rules", rules], capture_output=True, text=True)
                    with self.subTest(name=name, part=part):
                        self.assertNotIn("Traceback", r.stderr)
                        if part[0] not in notes:
                            self.assertEqual((r.returncode, r.stdout), (2, ""))
                            self.assertIn(f"{name}.json falta, no se deja leer o esta incompleto", r.stderr)
                path.write_text(whole, encoding="utf-8")

    def test_deeply_nested_json_is_unreadable_not_a_crash(self):
        for text in ("[" * 200000, "[" * 200000 + "]" * 200000, '{"a":' * 200000):
            r = run_text(text)
            self.assertEqual(r.returncode, 2, r.stderr[-300:])
            self.assertEqual(r.stderr, "error: el JSON tiene demasiados niveles anidados\n")

    def test_unknown_rules(self):
        for name in ("nope", "tablas-sispro"):
            r = run(EX / "valido.sintetico.json", "--rules", name)
            self.assertEqual((r.returncode, r.stderr), (2, f"error: no existen las reglas {name}; hay: res-948-2026, res-948-2026-v004\n"))

    def test_file_with_utf8_bom_is_read(self):
        r = run_text((EX / "valido.sintetico.json").read_text(encoding="utf-8"), encoding="utf-8-sig")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nan_and_infinity_are_errors_not_a_crash(self):
        text = (EX / "valido.sintetico.json").read_text(encoding="utf-8")
        for value in ("NaN", "Infinity", "1e400"):
            d = json.loads(text)
            d["usuarios"][0]["consecutivo"] = "@"
            r = run_text(json.dumps(d).replace('"@"', value))
            self.assertEqual(r.returncode, 1, value + r.stderr)
            self.assertIn("$.usuarios[0].consecutivo: debe ser numero", r.stdout)

    def test_keys_that_the_console_cannot_print_are_not_a_crash(self):
        for key in ("\ud800", "\u00f1"):
            d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
            d["usuarios"][0]["servicios"][key] = []
            for codec in ("ascii", "cp1252", "utf-8"):
                env = {**os.environ, "PYTHONIOENCODING": codec}
                r = run_text(json.dumps(d), env=env)
                self.assertEqual((r.returncode, r.stderr), (1, ""), codec)
                self.assertIn("seccion desconocida", r.stdout)
                r = run_text(json.dumps(d), "--json", env=env)
                self.assertEqual((r.returncode, r.stderr), (1, ""), codec)
                self.assertEqual(json.loads(r.stdout)["errors"][0]["path"], f"$.usuarios[0].servicios.{key}")

    def test_half_a_unicode_character_is_an_error(self):
        for value in ("\ud800" * 6, "89020\udfff"):
            self.assertIn("codConsulta: lleva un caracter Unicode incompleto", self.check({"consultas": [self.consulta(codConsulta=value)]}))
        self.assertIn("numAutorizacion: lleva un caracter", self.check({"consultas": [self.consulta(numAutorizacion="\ud800")]}))
        self.assertIn("OK", self.check({"consultas": [self.consulta(numAutorizacion="\U0001f600")]}))  # a full pair in the file

    def test_unknown_service_section_is_an_error(self):
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        d["usuarios"][0]["servicios"]["Consultas"] = [{}]
        r = run_text(json.dumps(d))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("$.usuarios[0].servicios.Consultas: seccion desconocida", r.stdout)

    def test_repeated_key_is_rejected(self):
        text = (EX / "valido.sintetico.json").read_text(encoding="utf-8")
        r = run_text(text.replace('"consultas":', '"consultas": [{}], "consultas":', 1))
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("clave repetida en el JSON: 'consultas'", r.stderr)

    def check(self, servicios, *a, **usuario):
        """Errors for the valid example reduced to one user with these services. All data is invented."""
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        u = {**d["usuarios"][0], "codZonaTerritorialResidencia": "01", "registroSIRAS": None, **usuario}
        d["usuarios"] = [{**u, "servicios": servicios}]
        return self.errors(d, *a)

    def errors(self, d, *a):
        r = run_text(json.dumps(d), *a)
        self.assertEqual((r.stderr, r.returncode in (0, 1)), ("", True))
        return r.stdout

    def consulta(self, **changes):
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        return {**d["usuarios"][0]["servicios"]["consultas"][0], "codServicio": 328, **changes}

    def test_discharge_and_death_fields_are_required(self):
        egreso = {"codDiagnosticoPrincipalE": "K359", "codDiagnosticoRelacionadoE1": None,
                  "codDiagnosticoRelacionadoE2": None, "codDiagnosticoRelacionadoE3": None,
                  "codDiagnosticoCausaMuerte": None}
        urgencias = {"codPrestador": "110000000001", "fechaInicioAtencion": "2026-06-10 09:30",
                     "causaMotivoAtencion": "38", "codDiagnosticoPrincipal": "K359",
                     "condicionDestinoUsuarioEgreso": "01", "fechaEgreso": "2026-06-10 18:00", "consecutivo": 1}
        nacido = {"codPrestador": "110000000001", "tipoDocumentoIdentificacion": "CN",
                  "numDocumentoIdentificacion": "9999999995", "fechaNacimiento": "2026-06-10 09:30",
                  "edadGestacional": 39, "numConsultasCPrenatal": 6, "codSexoBiologico": "02", "peso": 3100,
                  "condicionDestinoUsuarioEgreso": "01", "fechaEgreso": "2026-06-11 09:30", "consecutivo": 1}
        cases = {
            "urgencias": (urgencias, egreso),
            "hospitalizacion": ({**urgencias, "viaIngresoServicioSalud": "02", "numAutorizacion": None},
                                {**egreso, "codComplicacion": None}),
            "recienNacidos": (nacido, {"codDiagnosticoPrincipal": "P599", "codDiagnosticoCausaMuerte": None}),
        }
        for section, (base, new) in cases.items():
            self.assertIn("OK", self.check({section: [{**base, **new}]}))
            out = self.check({section: [base]})
            for name in new:
                self.assertIn(f"{section}[0].{name}: campo obligatorio ausente", out)
            main = "codDiagnosticoPrincipal" if section == "recienNacidos" else "codDiagnosticoPrincipalE"
            self.assertIn(f"{section}[0].{main}: no puede ser null",
                          self.check({section: [{**base, **new, main: None}]}))

    def test_user_zone_and_siras(self):
        ok = {"consultas": [self.consulta()]}
        self.assertIn("OK", self.check(ok))
        self.assertIn("OK", self.check(ok, codPaisResidencia="724", codZonaTerritorialResidencia=None))
        self.assertIn("OK", self.check(ok, tipoUsuario="10", registroSIRAS="SINTETICO1"))
        for empty in (None, ""):
            self.assertIn("codZonaTerritorialResidencia: obligatorio cuando codPaisResidencia es 170",
                          self.check(ok, codZonaTerritorialResidencia=empty))
            self.assertIn("registroSIRAS: obligatorio cuando tipoUsuario es 10",
                          self.check(ok, *FIRST, tipoUsuario="10", registroSIRAS=empty))
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        for name in ("codZonaTerritorialResidencia", "registroSIRAS"):
            d["usuarios"][0].pop(name, None)
            self.assertIn(f"$.usuarios[0].{name}: campo obligatorio ausente", self.errors(d))

    def test_no_users_or_no_services_is_an_error(self):
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        d["usuarios"] = []
        self.assertIn("$.usuarios: no hay usuarios", self.errors(d))
        for servicios in ({}, {"consultas": []}, {"consultas": [], "urgencias": []}):
            self.assertIn("$.usuarios[0].servicios: debe tener al menos un registro", self.check(servicios))

    def test_negative_numbers_and_zero_quantities_are_errors(self):
        out = self.check({"consultas": [self.consulta(vrServicio=-5000, valorPagoModerador=-0.5)]})
        self.assertIn("consultas[0].vrServicio: no puede ser negativo", out)
        self.assertIn("consultas[0].valorPagoModerador: no puede ser negativo", out)
        self.assertIn("OK", self.check({"consultas": [self.consulta(vrServicio=0)]}))
        for section, name in (("medicamentos", "cantidadMedicamento"), ("otrosServicios", "cantidadOS")):
            self.assertIn(f"{section}[0].{name}: no puede ser negativo", self.check({section: [{name: -3}]}))
            self.assertIn(f"{section}[0].{name}: debe ser mayor que cero", self.check({section: [{name: 0}]}))

    def medicamento(self, **changes):
        return {"codPrestador": "110000000001", "idMIPRES": None, "fechaDispensAdmon": "2026-06-10 09:30",
                "codDiagnosticoPrincipal": "K469", "codDiagnosticoRelacionado": None, "tipoMedicamento": "03",
                "codTecnologiaSalud": None, "nomTecnologiaSalud": "PRINCIPIO INVENTADO", "concentracionMedicamento": 10,
                "unidadMedida": 1, "formaFarmaceutica": "123456", "unidadMinDispensa": 1, "cantidadMedicamento": 10,
                "diasTratamiento": 5, "tipoDocumentoIdentificacion": None, "numDocumentoIdentificacion": None,
                "vrUnitMedicamento": 0, "vrServicio": 0, "conceptoRecaudo": "05", "valorPagoModerador": 0,
                "numFEVPagoModerador": None, "consecutivo": 1, "codDiagnosticoPrincipalCIE11": None,
                "nomCodDiagnosticoPrincipalCIE11": None, "codDiagnosticoRelacionadoCIE11": None,
                "nomCodDiagnosticoRelacionadoCIE11": None, "vrDispensacion": 0, "codigoVIDA": None, **changes}

    def test_zero_quantity_only_in_compounded_medicines(self):
        first = self.medicamento()
        self.assertIn("OK", self.check({"medicamentos": [first, self.medicamento(cantidadMedicamento=0, consecutivo=2)]}))
        for tipo in ("01", "02", "04", None):
            self.assertIn("medicamentos[0].cantidadMedicamento: debe ser mayor que cero",
                          self.check({"medicamentos": [self.medicamento(cantidadMedicamento=0, tipoMedicamento=tipo)]}))
        for value, msg in ((-1, "no puede ser negativo"), (None, "no puede ser null"), (False, "debe ser numero")):
            self.assertIn(f"medicamentos[0].cantidadMedicamento: {msg}",
                          self.check({"medicamentos": [self.medicamento(cantidadMedicamento=value)]}))

    def test_other_services_quantity_has_1_to_5_digits(self):
        base = {"codPrestador": "110000000001", "numAutorizacion": None, "idMIPRES": None,
                "fechaSuministroTecnologia": "2026-06-10 09:30", "tipoOS": "01", "codTecnologiaSalud": "T2387G",
                "nomTecnologiaSalud": "Dispositivo", "tipoDocumentoIdentificacion": "CC",
                "numDocumentoIdentificacion": "9999999992", "vrUnitOS": 0, "vrServicio": 0, "conceptoRecaudo": "05",
                "valorPagoModerador": 0, "numFEVPagoModerador": None, "consecutivo": 1}
        for value in (1, 5, 116, 12345):
            self.assertIn("OK", self.check({"otrosServicios": [{**base, "cantidadOS": value}]}))
        self.assertIn("otrosServicios[0].cantidadOS: tamano 6",
                      self.check({"otrosServicios": [{**base, "cantidadOS": 123456}]}))

    def test_prenatal_visits_have_1_or_2_digits(self):
        for value in (0, 2, 15):
            self.assertNotIn("numConsultasCPrenatal", self.check({"recienNacidos": [{"numConsultasCPrenatal": value}]}))
        self.assertIn("numConsultasCPrenatal: tamano 3",
                      self.check({"recienNacidos": [{"numConsultasCPrenatal": 100}]}))

    def test_siras_must_be_null_unless_user_type_is_10(self):  # first version
        ok = {"consultas": [self.consulta()]}
        for tipo in ("01", "14"):
            self.assertIn("$.usuarios[0].registroSIRAS: debe ser null cuando tipoUsuario no es 10",
                          self.check(ok, *FIRST, tipoUsuario=tipo, registroSIRAS="SINTETICO1"))
        out = self.check(ok, registroSIRAS="")
        self.assertIn("registroSIRAS: aviso", out)
        self.assertIn("OK", out)

    def test_service_code_has_3_or_4_digits(self):
        for value in (1, 12, 12345, None):
            self.assertIn("consultas[0].codServicio: ", self.check({"consultas": [self.consulta(codServicio=value)]}))
            self.assertIn("procedimientos[0].codServicio: ", self.check({"procedimientos": [{"codServicio": value}]}))
        for value in (328, 1101):
            self.assertIn("OK", self.check({"consultas": [self.consulta(codServicio=value)]}))
        for text in ("328.0", "32800e-2", "1.101e3"):
            self.assertIn("OK", self.with_number("consultas", "codServicio", text), text)
        self.assertIn("consultas[0].codServicio: debe ser un numero entero", self.with_number("consultas", "codServicio", "328.5"))

    def test_every_field_cites_the_norm(self):
        for file in (ROOT / "rules").glob("res-*.json"):
            rules = json.loads(file.read_text(encoding="utf-8"))
            self.assertEqual(rules["version"], file.stem)
            cited = rules.get("fuente_campos", {})
            sections = {"raiz": rules["raiz"], "usuarios": rules["usuarios"], **rules["servicios"]}
            self.assertEqual(set(cited), {f"{s}.{name}" for s, fields in sections.items() for name in fields})
            for path, source in cited.items():
                self.assertRegex(source, r"^seccion 4\.\d(\.\d)?, campo [A-Z]\d\d, pag\. \d+", path)

    # Documento Técnico 1, version 004 against the first one: one test per difference in what this program checks.

    def test_v004_consultation_value_has_1_to_15_digits(self):  # field C17
        big = {"consultas": [self.consulta(vrServicio=123456789012345)]}
        self.assertIn("OK", self.check(big))
        self.assertIn("vrServicio: tamano 15", self.check(big, *FIRST))
        self.assertIn("vrServicio: tamano 16", self.check({"consultas": [self.consulta(vrServicio=1234567890123456)]}))

    def test_v004_consultation_value_cannot_be_null(self):  # field C17: the minimum went from 0 to 1
        none = {"consultas": [self.consulta(vrServicio=None)]}
        self.assertIn("vrServicio: no puede ser null", self.check(none))
        self.assertNotIn("vrServicio", self.check(none, *FIRST))

    def test_v004_mipres_delivery_id_has_1_to_19_characters(self):  # fields P03, M03 and S03
        for section in ("procedimientos", "medicamentos", "otrosServicios"):
            for size in (1, 7, 19):
                self.assertNotIn("idMIPRES", self.check({section: [{"idMIPRES": "9" * size}]}), section)
            for size in (20, 25):
                self.assertIn(f"{section}[0].idMIPRES: tamano {size}", self.check({section: [{"idMIPRES": "9" * size}]}))
            self.assertIn(f"{section}[0].idMIPRES: tamano 7", self.check({section: [{"idMIPRES": "9" * 7}]}, *FIRST))
            self.assertNotIn("idMIPRES", self.check({section: [{"idMIPRES": None}]}), section)

    def test_v004_authorization_is_the_mipres_prescription(self):  # field P04
        def out(size, mipres, *a):
            return self.check({"procedimientos": [{"idMIPRES": mipres, "numAutorizacion": "9" * size if size else None}]}, *a)
        for size in (0, 9, 30):
            self.assertIn("procedimientos[0].numAutorizacion: aviso: con idMIPRES informado", out(size, "9999999"))
            self.assertNotIn("numAutorizacion", out(size, None))
        self.assertNotIn("numAutorizacion", out(20, "9999999"))
        self.assertNotIn("numAutorizacion", out(9, "9" * 19, *FIRST))

    def test_v004_siras_is_for_user_types_10_and_14(self):  # field U12
        ok = {"consultas": [self.consulta()]}
        for tipo in ("10", "14"):
            out = self.check(ok, tipoUsuario=tipo, registroSIRAS="SINTETICO1")
            self.assertIn("OK", out)
            self.assertNotIn("aviso", out)
        self.assertIn("registroSIRAS: debe ser null cuando tipoUsuario no es 10 ni 14",
                      self.check(ok, tipoUsuario="01", registroSIRAS="SINTETICO1"))

    def test_v004_missing_siras_is_a_warning(self):  # rule RVC095: rejection in the first version, notification in 004
        ok = {"consultas": [self.consulta()]}
        for tipo in ("10", "14"):
            for empty in (None, ""):
                out = self.check(ok, tipoUsuario=tipo, registroSIRAS=empty)
                self.assertIn("OK", out)
                self.assertEqual(out.count("registroSIRAS: aviso: falta el registro SIRAS"), 1)
                self.assertNotIn("la norma pide null", out)
        self.assertNotIn("aviso", self.check(ok, tipoUsuario="01", registroSIRAS=None))

    def test_v004_document_type_si_has_10_digits(self):  # field U02
        ok = {"consultas": [self.consulta()]}
        for number in ("9" * 9, "9" * 11, "99999-9999"):
            out = self.check(ok, tipoDocumentoIdentificacion="SI", numDocumentoIdentificacion=number)
            self.assertIn("usuarios[0].numDocumentoIdentificacion: aviso: con el tipo de documento SI", out)
            self.assertIn("OK", out)
        self.assertNotIn("aviso", self.check(ok, tipoDocumentoIdentificacion="SI", numDocumentoIdentificacion="9999999991"))
        self.assertNotIn("aviso", self.check(ok, tipoDocumentoIdentificacion="PA", numDocumentoIdentificacion="9" * 9))
        self.assertNotIn("aviso", self.check(ok, *FIRST, tipoDocumentoIdentificacion="SI", numDocumentoIdentificacion="9" * 9))

    def test_v004_newborn_weight_is_400_to_6000_grams(self):  # field N08, rule RVC058
        for value in (400, 499, 5001, 6000):
            self.assertNotIn("peso", self.check({"recienNacidos": [{"peso": value}]}))
        for value in (399, 6001):
            self.assertIn("recienNacidos[0].peso: debe estar entre 400 y 6000", self.check({"recienNacidos": [{"peso": value}]}))

    def test_v004_time_grows_with_the_number_of_warnings_not_its_square(self):
        import runpy, time
        check_array = runpy.run_path(str(BIN))["check_array"]
        users, warnings = [{"registroSIRAS": "", "tipoUsuario": "10"}] * 20000, []
        start = time.process_time()
        check_array(users, {"registroSIRAS": "C:0,1-60"}, "$.usuarios", [], warnings, [["registroSIRAS", "tipoUsuario", ["10"], ".+", "falta"]])
        self.assertLess(time.process_time() - start, 2)
        self.assertEqual(warnings, [(f"$.usuarios[{i}].registroSIRAS", "falta") for i in range(20000)])

    def test_v004_own_warnings_say_that_it_can_be_a_rejection(self):  # fields U02 and P04: the PDF gives no severity
        out = self.check({"procedimientos": [{"idMIPRES": "9999999", "numAutorizacion": None}]},
                         tipoDocumentoIdentificacion="SI", numDocumentoIdentificacion="9" * 9)
        for field in ("U02", "P04"):
            self.assertIn(f"(campo {field}); puede ser rechazo", out)

    def test_help_says_which_version_of_the_annex(self):
        out = run("--help").stdout
        for text in ("version 004", "15 December 2026", "versión 004", "15 de diciembre de 2026", "Exit codes: 0"):
            self.assertIn(text, out)

    def test_help_does_not_crash_on_an_ascii_console(self):  # the text has accents
        r = run("--help", env={**os.environ, "PYTHONIOENCODING": "ascii"})
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_empty_string_is_a_warning_not_an_error(self):
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        self.assertNotIn("aviso", self.errors(d))
        d["tipoNota"] = d["numNota"] = ""
        c = d["usuarios"][0]["servicios"]["consultas"][0]
        c["codDiagnosticoRelacionado1"] = c["numFEVPagoModerador"] = ""
        paths = ["$.tipoNota", "$.numNota", "$.usuarios[0].servicios.consultas[0].codDiagnosticoRelacionado1",
                 "$.usuarios[0].servicios.consultas[0].numFEVPagoModerador"]
        r = run_text(json.dumps(d))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("OK", r.stdout)
        for p in paths:
            self.assertIn(f"{p}: aviso: ", r.stdout)
        out = json.loads(run_text(json.dumps(d), "--json").stdout)
        self.assertTrue(out["valid"])
        self.assertEqual(out["errors"], [])
        self.assertEqual([w["path"] for w in out.get("warnings", [])], paths)
        c["codConsulta"] = ""  # required: still an error, never a warning
        r = run_text(json.dumps(d))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertNotIn("codConsulta: aviso", r.stdout)

    def test_padding_spaces_are_errors(self):
        ok = {"consultas": [self.consulta()]}
        msg = "no debe llevar espacios de relleno"
        for value in ("     ", "8902 ", " 8902", "\t\n\t\n\t"):
            self.assertIn(f"codMunicipioResidencia: {msg}", self.check(ok, codMunicipioResidencia=value))
        self.assertIn(f"registroSIRAS: {msg}", self.check(ok, tipoUsuario="10", registroSIRAS=" "))
        self.assertIn(f"codConsulta: {msg}", self.check({"consultas": [self.consulta(codConsulta="8902  ")]}))

    def test_treatment_days_start_at_1(self):
        self.assertIn("medicamentos[0].diasTratamiento: debe ser mayor que cero",
                      self.check({"medicamentos": [self.medicamento(diasTratamiento=0)]}))
        self.assertIn("OK", self.check({"medicamentos": [self.medicamento(diasTratamiento=1)]}))

    def test_treatment_days_are_whole_days(self):  # field M15: no fractions, round up
        for value in (0.5, 1.5, 30.25):
            self.assertIn("medicamentos[0].diasTratamiento: debe ser un numero entero",
                          self.check({"medicamentos": [self.medicamento(diasTratamiento=value)]}))
        for value in (1.0, 30, 365):
            self.assertIn("OK", self.check({"medicamentos": [self.medicamento(diasTratamiento=value)]}))

    def with_number(self, section, name, text, *a):
        """Errors for one record whose field is this number, written exactly like this in the file."""
        record = {"consultas": self.consulta, "medicamentos": self.medicamento}.get(section, lambda **c: c)
        d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
        d["usuarios"] = [{**d["usuarios"][0], "servicios": {section: [record(**{name: "@"})]}}]
        r = run_text(json.dumps(d).replace('"@"', text), *a)
        self.assertEqual((r.stderr, r.returncode in (0, 1)), ("", True))
        return r.stdout

    def test_numbers_take_no_decimals(self):  # section 1.5: 1,105.13 "No es posible" in 0-11 and 1-11
        for version in ("res-948-2026", "res-948-2026-v004"):
            rules = json.loads((ROOT / "rules" / f"{version}.json").read_text(encoding="utf-8"))
            fields = [(s, n) for s, f in rules["servicios"].items() for n, spec in f.items()
                      if spec.startswith("N") and n != "concentracionMedicamento"]
            self.assertEqual(len(fields), 27)
            for section, name in fields:
                self.assertIn(f"{section}[0].{name}: debe ser un numero entero", self.with_number(section, name, "328.7", "--rules", version))
        for text in ("5000.50", "5000.0000000000000001", "1e-400", "50005e-1"):
            self.assertIn("consultas[0].vrServicio: debe ser un numero entero", self.with_number("consultas", "vrServicio", text))

    def test_concentration_has_up_to_10_whole_digits_and_14_decimals(self):  # field M10: 0-24 (10,14)
        for text in ("0", "0.5", "10", "1234567890", "0.12345678901234", "1234567890.12345678901234", "5e-14", "1.5e3"):
            self.assertIn("OK", self.with_number("medicamentos", "concentracionMedicamento", text), text)
        self.assertIn("OK", self.with_number("medicamentos", "concentracionMedicamento", "null"))
        for text, whole, places in (("12345678901", 11, 0), ("12345678901234", 14, 0), ("12345678901.5", 11, 1), ("0.123456789012345", 1, 15),
                                    ("1234567890.123456789012345", 10, 15), ("5e-15", 1, 15), ("1e10", 11, 0)):
            for a in ((), FIRST):
                self.assertIn(f"medicamentos[0].concentracionMedicamento: {whole} cifras enteras y {places} decimales",
                              self.with_number("medicamentos", "concentracionMedicamento", text, *a))

    def test_whole_numbers_are_accepted_however_they_are_written(self):
        for text in ("0", "0.0", "0e400", "5000", "5000.0", "5000.00", "5e3", "5E+3", "1.5e3", "50000e-1", "9999999999", "9999999999.0",
                     "0e" + "9" * 30, "0E+" + "9" * 30, "0.0e" + "9" * 30, "0e-" + "9" * 30):
            self.assertIn("OK", self.with_number("consultas", "vrServicio", text), text)
        self.assertIn("OK", self.with_number("medicamentos", "vrServicio", "999999999999999"))
        self.assertIn("medicamentos[0].vrServicio: tamano 16", self.with_number("medicamentos", "vrServicio", "9999999999999999"))
        self.assertIn("medicamentos[0].vrServicio: tamano 30", self.with_number("medicamentos", "vrServicio", "9" * 30 + ".0"))

    def test_rules_that_compare_numbers_read_them_however_they_are_written(self):
        """RVC057, RVC094 and RVC097 skipped 5000.0 and 5e3. All data is invented."""
        def found(section, item):  # numbers go in as text, so that they reach the file as written
            d = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))
            d["usuarios"] = [{**d["usuarios"][0], "servicios": {section: [{k: f"@{v}@" for k, v in item.items()}]}}]
            out = run_text(json.dumps(d).replace('"@', "").replace('@"', "")).stdout
            return {r for r in ("RVC057", "RVC094", "RVC097") if r in out}
        for bad in ("50", "50.0", "50.00", "5e1", "5E+1", "500e-1"):
            self.assertEqual(found("recienNacidos", {"edadGestacional": bad, "numConsultasCPrenatal": bad}), {"RVC057", "RVC097"}, bad)
            line = {"vrServicio": bad, "cantidadMedicamento": 2, "vrUnitMedicamento": 3}
            self.assertEqual(found("medicamentos", line), {"RVC094"}, bad)
            self.assertEqual(found("medicamentos", {**line, "vrUnitMedicamento": "25.0"}), set(), bad)
            for name in ("cantidadMedicamento", "vrUnitMedicamento"):
                self.assertEqual(found("medicamentos", {"vrServicio": 50, "cantidadMedicamento": 3, "vrUnitMedicamento": 3, name: bad}), {"RVC094"}, bad)
        for zero in ("0", "-0", "0.0", "-0.0", "0e400", "0E+99999"):
            self.assertEqual(found("recienNacidos", {"edadGestacional": zero, "numConsultasCPrenatal": zero}), {"RVC057"}, zero)
        self.assertEqual(found("recienNacidos", {"edadGestacional": "40.0", "numConsultasCPrenatal": "1e1"}), set())
        for other in ("true", "50.5", "1e400"):  # not a whole number: its own error, and no comparison
            self.assertEqual(found("recienNacidos", {"edadGestacional": other}), set(), other)

    def test_extreme_exponents_are_errors_not_a_crash(self):
        for text in ("1e400", "0." + "0" * 5000 + "1", "9" * 5000 + ".5"):
            self.assertIn("consultas[0].vrServicio: debe ser", self.with_number("consultas", "vrServicio", text), text[:20])
        for text in ("1e" + "9" * 30, "1e-" + "9" * 30):
            self.assertIn("consultas[0].vrServicio: debe ser numero", self.with_number("consultas", "vrServicio", text), text[:20])

    def test_invisible_characters_in_required_fields_are_errors(self):
        ok = {"consultas": [self.consulta()]}
        msg = "no debe llevar caracteres invisibles"
        for char in "\u200b\u200d\u2060\ufeff\u00ad\u202e\u3164\u2800\ufe0f\0":
            with self.subTest(char=f"U+{ord(char):04X}"):
                self.assertIn(f"codConsulta: {msg}", self.check({"consultas": [self.consulta(codConsulta=char * 6)]}))
                self.assertIn(f"codConsulta: {msg}", self.check({"consultas": [self.consulta(codConsulta="89020" + char)]}))
                self.assertIn(f"codMunicipioResidencia: {msg}", self.check(ok, codMunicipioResidencia=char * 5))
                self.assertIn(f"registroSIRAS: {msg}", self.check(ok, *FIRST, tipoUsuario="10", registroSIRAS=char))
                self.assertIn("registroSIRAS: aviso", self.check(ok, tipoUsuario="10", registroSIRAS=char))

    def test_invisible_check_leaves_other_text_alone(self):
        self.assertIn("OK", self.check({"consultas": [self.consulta(numDocumentoIdentificacion="\u00d1A\u00d1\u00c9-1 2")]}))
        self.assertIn("OK", self.check({"medicamentos": [self.medicamento(nomTecnologiaSalud="Acido\u200b f\u00f3lico")]}))
        self.assertIn("OK", self.check({"consultas": [self.consulta()]}, codPaisResidencia="724",
                                       codMunicipioResidencia=None, codZonaTerritorialResidencia=None))

    def test_municipality_is_required_in_colombia(self):
        ok = {"consultas": [self.consulta()]}
        for empty in (None, ""):
            out = self.check(ok, codMunicipioResidencia=empty)
            self.assertIn("codMunicipioResidencia: obligatorio cuando codPaisResidencia es 170", out)
            self.assertNotIn("aviso", out)  # do not suggest null where null is rejected
        self.assertIn("OK", self.check(ok, codPaisResidencia="724", codMunicipioResidencia=None,
                                       codZonaTerritorialResidencia=None))

    def test_valid_example_has_no_repeated_users(self):
        users = json.loads((EX / "valido.sintetico.json").read_text(encoding="utf-8"))["usuarios"]
        ids = {(u["tipoDocumentoIdentificacion"], u["numDocumentoIdentificacion"]) for u in users}
        self.assertEqual(len(ids), len(users))  # RVG12

    def test_identity_numbers_are_plain_filler(self):
        # A made-up number can still belong to somebody. 222222222 is the one DIAN uses for buyers that cannot be identified
        # (Resolución 1255 de 2022, art. 19, par. 1), and a document made of nines is filler at first sight. "12" is the short NIT of the invalid example.
        found = 0
        for f in [*EX.glob("*.json"), Path(__file__)]:
            for key, number in re.findall(r'"(numDocumentoIdObligado|numDocumentoIdentificacion)": "([^"]*)"', f.read_text(encoding="utf-8")):
                found += 1
                filler = r"222222222|12" if key == "numDocumentoIdObligado" else r"9{9}\d"
                self.assertRegex(number, "^(%s)$" % filler, f"{f.name}: use filler for {key}")
        self.assertGreater(found, 8)

    # Version 004: fields checked only when the file brings them. Every code and name here is made up.

    CIE11 = {"consultas": ("Principal", "Relacionado1", "Relacionado2", "Relacionado3"),
             "procedimientos": ("Principal", "Relacionado", "Complicacion"),
             "urgencias": ("Principal", "PrincipalE", "RelacionadoE1", "RelacionadoE2", "RelacionadoE3", "CausaMuerte"),
             "hospitalizacion": ("Principal", "PrincipalE", "RelacionadoE1", "RelacionadoE2", "RelacionadoE3", "CausaMuerte", "Complicacion"),
             "recienNacidos": ("Principal", "CausaMuerte"),
             "medicamentos": ("Principal", "Relacionado"),
             "otrosServicios": ()}

    def optional_strings(self):
        """(section, field, shortest, longest) of the 55 text fields: CIE-11 codes and names, and codigoVIDA."""
        short = {("consultas", "codDiagnosticoRelacionado2CIE11"): 1, ("consultas", "codDiagnosticoRelacionado3CIE11"): 1,
                 ("procedimientos", "codComplicacionCIE11"): 1, ("consultas", "nomCodDiagnosticoPrincipalCIE11"): 4}
        for section, kinds in self.CIE11.items():
            for kind in kinds:
                name = "Complicacion" if kind == "Complicacion" else "Diagnostico" + kind
                for prefix, lo, hi in (("cod", 4, 256), ("nomCod", 1, 1000)):
                    field = f"{prefix}{name}CIE11"
                    yield section, field, short.get((section, field), lo), hi
            yield section, "codigoVIDA", 1, 256

    def filled(self, value):
        """Output for a file where each of the 55 text fields is value(shortest, longest)."""
        services = {section: [{}] for section in self.CIE11}
        for section, field, lo, hi in self.optional_strings():
            services[section][0][field] = value(lo, hi)
        return self.check(services)

    def assert_in_every_field(self, message, out):
        for section, field, _, _ in self.optional_strings():
            with self.subTest(section=section, field=field):
                self.assertIn(f"{section}[0].{field}: {message}", out)

    def test_v004_optional_fields_are_text(self):
        self.assertEqual(len(list(self.optional_strings())), 55)
        for wrong in (12345, True, ["XX00"]):
            self.assert_in_every_field("debe ser cadena", self.filled(lambda lo, hi: wrong))
        self.assert_in_every_field("no debe llevar espacios de relleno", self.filled(lambda lo, hi: " INVENTADO"))
        self.assert_in_every_field("lleva un caracter Unicode incompleto", self.filled(lambda lo, hi: "XX00\ud800"))
        self.assert_in_every_field("aviso: cadena vacia", self.filled(lambda lo, hi: ""))

    def test_v004_optional_fields_have_the_size_of_the_table(self):
        self.assert_in_every_field("tamano ", self.filled(lambda lo, hi: "X" * (hi + 1)))
        for right in (lambda lo, hi: "X" * lo, lambda lo, hi: "X" * hi, lambda lo, hi: None):
            out = self.filled(right)
            for section, field, _, _ in self.optional_strings():
                self.assertNotIn(f"].{field}:", out, section)
        out = self.filled(lambda lo, hi: "X" * (lo - 1) or None)
        for section, field, lo, _ in self.optional_strings():
            self.assertEqual(f"{section}[0].{field}: tamano 3" in out, lo == 4, f"{section}.{field}")

    MISSING = "(CIE-11, codigoVIDA, vrDispensacion): la norma pide null o 0 cuando no hay dato (pag. 8)"
    OPTIONAL = ", aunque codDiagnosticoPrincipalCIE11 de medicamentos (M24) es opcional en la transicion (pag. 92)"

    def test_v004_missing_optional_fields_give_one_warning_per_file(self):
        empty = {section: [{}] for section in self.CIE11}
        out = self.check(empty)
        self.assertIn("codPrestador: campo obligatorio ausente", out)
        self.assertEqual(out.count(f"$: aviso: faltan 57 campos {self.MISSING}{self.OPTIONAL}; puede ser rechazo"), 1)
        for word in ("CIE11: ", "codigoVIDA: ", "vrDispensacion: "):
            self.assertNotIn(word, out)
        self.assertNotIn(self.MISSING, self.check(empty, *FIRST))

    def test_v004_missing_optional_fields_are_not_an_error(self):
        first, second = self.medicamento(), self.medicamento(consecutivo=2)
        self.assertNotIn("aviso", self.check({"medicamentos": [first, second]}))
        del second["codigoVIDA"]
        out = self.check({"medicamentos": [first, second]})
        self.assertIn(f"$: aviso: falta 1 campo {self.MISSING}; puede ser rechazo", out)
        self.assertIn("OK", out)
        del first["codigoVIDA"], first["vrDispensacion"]
        self.assertIn("$: aviso: faltan 3 campos", self.check({"medicamentos": [first, second]}))
        self.assertNotIn(self.MISSING, self.check({"medicamentos": [3, None]}))

    def test_v004_warning_says_that_m24_is_optional_only_when_it_is_missing(self):
        code = "codDiagnosticoPrincipalCIE11"  # the same name is in other sections, where the PDF does not call it optional
        medicine, visit = self.medicamento(), self.consulta()
        del medicine[code], visit[code]
        out = self.check({"medicamentos": [medicine]})
        self.assertIn(f"$: aviso: falta 1 campo {self.MISSING}{self.OPTIONAL}; puede ser rechazo", out)
        self.assertIn("OK", out)
        self.assertIn(f"$: aviso: falta 1 campo {self.MISSING}; puede ser rechazo", self.check({"consultas": [visit]}))

    def test_v004_dispensing_value_is_a_whole_number(self):  # fields M28 and S18
        for section in ("medicamentos", "otrosServicios"):
            for value, message in (("0", "debe ser numero"), (-1, "no puede ser negativo"), (True, "debe ser numero"),
                                   (100.5, "debe ser un numero entero"), (10 ** 15, "tamano 16")):
                self.assertIn(f"{section}[0].vrDispensacion: {message}", self.check({section: [{"vrDispensacion": value}]}))
            for value in (0, 10 ** 15 - 1, None):
                self.assertNotIn("vrDispensacion: ", self.check({section: [{"vrDispensacion": value}]}))

    def test_v004_medicine_cie11_code_needs_its_name(self):  # field M25, mandatory when M24 has a value
        def out(**changes):
            return self.check({"medicamentos": [self.medicamento(**changes)]})
        code, name = "codDiagnosticoPrincipalCIE11", "nomCodDiagnosticoPrincipalCIE11"
        notice = f"medicamentos[0].{name}: aviso: con {code} informado"
        nameless = self.medicamento(**{code: "XX00"})
        del nameless[name]
        absent = self.check({"medicamentos": [nameless]})
        self.assertEqual((absent.count(notice), absent.count("aviso")), (1, 1))  # not in the count of missing fields as well
        for changes in ({code: "XX00", name: None}, {code: "XX00", name: ""}, {code: "XX00", name: "\u200b"}):
            self.assertEqual(out(**changes).count(notice), 1, changes)
            self.assertIn("(campo M25); puede ser rechazo", out(**changes))
            self.assertIn("OK", out(**changes))
        for changes in ({}, {code: None, name: None}, {name: None}, {code: "XX00", name: "Diagnostico inventado"}):
            self.assertNotIn("aviso", out(**changes), changes)

    def test_v004_newborn_document_number_is_not_checked(self):  # field N03: the table says number, the examples bring text
        for value in ("99999999999999", 99999999999999):
            self.assertNotIn("numDocumentoIdentificacion", self.check({"recienNacidos": [{"numDocumentoIdentificacion": value}]}))

    def test_runs_without_its_docstring(self):  # uv puts its own lines before the program when it installs it
        r = subprocess.run([sys.executable, "-OO", str(ROOT / "bin" / "rips-948-validator"), str(EX / "valido.sintetico.json")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_v004_codes_must_be_in_the_official_tables(self):  # RVC096 and the "Informar dato segun tabla de referencia" fields
        def out(**changes):
            return self.check({"consultas": [self.consulta(**changes)]})
        self.assertIn("OK", out())
        for field, value, table in (("codConsulta", "999999", "CUPSRips"), ("codDiagnosticoPrincipal", "E999", "CIE10"),
                                    ("codDiagnosticoRelacionado1", "E999", "CIE10"), ("codServicio", 999, "Servicios"),
                                    ("modalidadGrupoServicioTecSal", "99", "ModalidadAtencion"),
                                    ("finalidadTecnologiaSalud", "99", "RIPSFinalidadConsultaVersion2")):
            self.assertIn(f"consultas[0].{field}: el codigo no esta en la tabla {table} de SISPRO", out(**{field: value}))
        self.assertIn("consultas[0].tipoDocumentoIdentificacion: debe ser uno de CC, CE", out(tipoDocumentoIdentificacion="TI"))
        for field, value in (("codSexo", "X"), ("tipoUsuario", "99"), ("tipoDocumentoIdentificacion", "ZZ"), ("codMunicipioResidencia", "99999")):
            self.assertIn(f"usuarios[0].{field}: el codigo no esta en la tabla", self.check({"consultas": [self.consulta()]}, **{field: value}))
        for value in ("01", "02", "SI", "NO"):  # the Ministry's own examples use both columns of LstSiNo
            self.assertIn("OK", self.check({"consultas": [self.consulta()]}, incapacidad=value))
        disabled = out(codConsulta="517100")  # still in the table, but switched off
        self.assertIn("consultas[0].codConsulta: aviso: el codigo esta sin habilitar en la tabla CUPSRips", disabled)
        self.assertIn("OK", disabled)
        once = out(codConsulta="8902")  # a wrong size is one error, not two
        self.assertEqual(once.count("codConsulta"), 1)
        self.assertNotIn("SISPRO", self.check({"consultas": [self.consulta(codConsulta="999999")]}, *FIRST))

    def test_today_is_the_date_and_time_in_colombia(self):
        """At 7 pm in Colombia it is already tomorrow in UTC, so the clock of a server cannot decide what is in the future."""
        for minutes, future in ((30, True), (-30, False)):
            when = datetime.now(timezone(timedelta(hours=-5))) + timedelta(minutes=minutes)
            said = self.check({"consultas": [self.consulta(fechaInicioAtencion=when.strftime("%Y-%m-%d %H:%M"))]})
            self.assertEqual("(RVC013)" in said, future, said)

    def test_v004_document_type_fits_the_age(self):  # RVC007, with the ages of field U04
        def out(kind, born):
            return self.check({"consultas": [self.consulta(fechaInicioAtencion="2026-06-10 09:30")]}, tipoDocumentoIdentificacion=kind, fechaNacimiento=born)
        notice = "tipoDocumentoIdentificacion: aviso: no corresponde a la edad del usuario (RVC007, notificacion)"
        for kind, born in (("CC", "2008-06-11"), ("TI", "2007-06-10"), ("TI", "2019-06-11"), ("RC", "2018-06-10")):
            self.assertIn(notice, out(kind, born), (kind, born))
        for kind, born in (("CC", "2008-06-10"), ("TI", "2007-06-11"), ("TI", "2019-06-10"), ("RC", "2018-06-11"), ("PA", "2023-01-01")):
            self.assertNotIn(notice, out(kind, born), (kind, born))

if __name__ == "__main__":
    unittest.main()
