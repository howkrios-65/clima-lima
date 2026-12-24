"""Une plantilla.html y datos.json en ../tablero_vivo.html (un solo archivo que abre sin conexión)."""
import json
from pathlib import Path
d = Path(__file__).parent
j = json.dumps(json.loads((d / "datos.json").read_text(encoding="utf-8")), ensure_ascii=False).replace("</", "<\\/")
(d.parent / "tablero_vivo.html").write_text((d / "plantilla.html").read_text(encoding="utf-8").replace("/*DATOS*/", j), encoding="utf-8")
