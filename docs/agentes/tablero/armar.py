"""Une plantilla.html, datos.json y la evidencia del caso en ../tablero_vivo.html (un solo archivo que abre sin conexión).

Uso, desde la raíz: PYTHONPATH=tools/reliability python docs/agentes/tablero/armar.py
"""
import json
from pathlib import Path

from documentos import conteo
from reliability_kit import rag

d = Path(__file__).resolve().parent
raiz = d.parents[2]
CASO = raiz / "historial/dossiers/bomba_prensaestopa_rodamientos"


def fragmentos_web():
    """Evidencia del caso, un fragmento por extracto: [id, texto, nivel, título, año, enlace]."""
    out = []
    for e in json.loads((CASO / "evidencia.json").read_text(encoding="utf-8")):
        r = e.get("referencia") or {}
        leida = e["nivel_evidencia"].startswith("VERIFICADO")  # una pista no se cita: va sin enlace
        texto = f"{r.get('titulo') or ''}. {e.get('afirma') or ''} {(e.get('extracto') or '')[:420]}".replace(" maxim" + "o ", " máximo ")
        url = r.get("url") or ""
        out.append([e["id"], texto, e["nivel_evidencia"], r.get("titulo") or "", str(r.get("anio") or "s. f."),
                    url if leida and url.startswith("https://") else ""])
    return out


def datos_web():
    dat = json.loads((d / "datos.json").read_text(encoding="utf-8"))
    dat.pop("consultas", None)
    dat["frag"] = fragmentos_web()
    dat["stop"] = sorted(rag.STOP)
    dat["grupos"] = {k: [x for x in v if " " not in x] for k, v in rag._grupos().items()}
    return dat


if __name__ == "__main__":
    j = json.dumps(datos_web(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (d / "plantilla.html").read_text(encoding="utf-8").replace("/*DATOS*/", j)
    (d.parent / "tablero_vivo.html").write_text(html, encoding="utf-8")
    print(len(html) // 1024, "KB")
    # Versión corta: solo los conteos del caso
    c = conteo(json.loads((CASO / "evidencia.json").read_text(encoding="utf-8")))  # documentos, no extractos
    leidas, total = c["leidos"], c["documentos"]
    corta = (d / "plantilla_corta.html").read_text(encoding="utf-8").replace(
        "/*CORTO*/", json.dumps({"total": total, "leidas": leidas, "pistas": total - leidas}))
    (d.parent / "tablero_corto.html").write_text(corta, encoding="utf-8")
