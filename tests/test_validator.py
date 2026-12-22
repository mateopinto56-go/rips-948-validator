import json, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin" / "rips-948-validator"
EX = ROOT / "examples"

def run(*a):
    return subprocess.run(["python3", str(BIN), *map(str, a)], capture_output=True, text=True)

def run_text(text, encoding="utf-8"):
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "rips.json"
        f.write_text(text, encoding=encoding)
        return run(f)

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
        self.assertEqual(out["rules"], "res-948-2026")
        self.assertEqual(len(out["errors"]), 7)

    def test_null_only_where_allowed(self):
        d = json.loads((EX / "valido.sintetico.json").read_text())
        d["usuarios"][0]["servicios"]["consultas"][0]["codConsulta"] = None
        t = Path(self.id() + ".json"); t.write_text(json.dumps(d))
        try:
            r = run(t)
        finally:
            t.unlink()
        self.assertEqual(r.returncode, 1)
        self.assertIn("no puede ser null", r.stdout)

    def test_dates_with_spaces_or_wide_digits_are_errors(self):
        import runpy
        check = runpy.run_path(str(Path(__file__).resolve().parent.parent / "bin" / "rips-948-validator"))["check_value"]
        for value, spec in (("2026-01- 5", "C:10@d"), ("\uff12\uff10\uff12\uff16-01-05", "C:10@d"),
                            ("2026-1-5  09:30", "C:16@dt"), ("2026-01-05\n09:30", "C:16@dt")):
            self.assertIsNotNone(check(value, spec), repr(value))
        self.assertIsNone(check("2026-01-05 09:30", "C:16@dt"))

    def test_unreadable_input(self):
        self.assertEqual(run("no-existe.json").returncode, 2)

    def test_unknown_rules(self):
        self.assertEqual(run(EX / "valido.sintetico.json", "--rules", "nope").returncode, 2)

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

if __name__ == "__main__":
    unittest.main()
