import json, subprocess, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "bin" / "rips-948-validator"
EX = ROOT / "examples"

def run(*a):
    return subprocess.run(["python3", str(BIN), *map(str, a)], capture_output=True, text=True)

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

    def test_unreadable_input(self):
        self.assertEqual(run("no-existe.json").returncode, 2)

    def test_unknown_rules(self):
        self.assertEqual(run(EX / "valido.sintetico.json", "--rules", "nope").returncode, 2)

if __name__ == "__main__":
    unittest.main()
