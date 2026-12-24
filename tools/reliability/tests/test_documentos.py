import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "docs/agentes/tablero"))
from documentos import agrupar, conteo  # noqa: E402


def _e(i, titulo, url="", nivel="SOLO-SNIPPET"):
    return {"id": i, "referencia": {"titulo": titulo, "url": url}, "nivel_evidencia": nivel}


def test_varios_extractos_de_un_documento_cuentan_una_vez():
    ev = [_e("E-1", "Falla de rodamientos en bombas", "https://a.org/x", "VERIFICADO-TEXTO"),
          _e("E-2", "Falla de Rodamientos en bombas."), _e("E-3", "Otro nombre del mismo texto", "http://www.a.org/x/"),
          _e("E-4", "Documento distinto sobre sellos", "https://a.org/y")]
    g = agrupar(ev)
    assert g["E-1"] == g["E-2"] == g["E-3"] != g["E-4"]
    assert conteo(ev) == {"extractos": 4, "documentos": 2, "leidos": 1}
