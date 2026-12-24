"""Agrupa los extractos de evidencia por documento: mismo título o misma dirección web."""
import re


def agrupar(evidencia):
    """Devuelve {id de extracto: id del primer extracto de ese documento}."""
    padre = {}

    def raiz(x):
        while padre.setdefault(x, x) != x:
            x = padre[x]
        return x

    for e in evidencia:
        r = e.get("referencia") or {}
        t = re.sub(r"\W+", " ", (r.get("titulo") or "").lower()).strip()
        u = re.sub(r"^https?://(www\.|dx\.)?|[/#?]+$|(?<=\d)v\d+$", "", (r.get("url") or "").lower().strip())
        for clave in ([f"t:{t}"] if len(t) > 12 else []) + ([f"u:{u}"] if "/" in u else []):
            a, b = raiz(clave), raiz(f"i:{e['id']}")
            if a != b:
                padre[a] = b
    primero = {}
    return {e["id"]: primero.setdefault(raiz(f"i:{e['id']}"), e["id"]) for e in evidencia}


def conteo(evidencia):
    g = agrupar(evidencia)
    leidos = {g[e["id"]] for e in evidencia if e.get("nivel_evidencia", "").startswith("VERIFICADO")}
    return {"extractos": len(evidencia), "documentos": len(set(g.values())), "leidos": len(leidos)}
