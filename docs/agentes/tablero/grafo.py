"""Construye el grafo de conocimiento (notas y enlaces reales) y, con --boveda, una bóveda de notas Markdown.

Nodos: agentes, casos, hipótesis, modos de falla, ramas del árbol, etapas predictivas y documentos (sus extractos van juntos).
Enlaces: solo los que constan en los archivos (una nota cita E-xxxx; la traza dice qué agente trabajó en qué caso).

Uso, desde la raíz: PYTHONPATH=tools/reliability python docs/agentes/tablero/grafo.py [--boveda carpeta]
"""
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

d = Path(__file__).resolve().parent
raiz = d.parents[2]
sys.path[:0] = [str(raiz / ".claude/hooks"), str(raiz / "tools/reliability/tests")]
from documentos import agrupar  # noqa: E402
from chequeo import EMPRESAS  # noqa: E402
from test_agentes import BANNED  # noqa: E402

CASOS = {"bomba_centrifuga": "Bomba centrífuga", "bomba_prensaestopa_rodamientos": "Prensaestopa y rodamientos",
         "chumacera_polea_faja": "Chumacera de polea", "sello_marco_filtro_prensa_elastomeros": "Sello de filtro prensa"}


def comercial(t):
    return bool(EMPRESAS.search(t) or BANNED.search(t))


def corta(t, n):
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",.;:(") + "…"


def construir():
    N, E = {}, set()
    dat = json.loads((d / "datos.json").read_text(encoding="utf-8"))
    for a in dat["agentes"]:
        N["ag:" + a["id"]] = dict(t="agente", n=a["nombre"], x=a["que"])
        if a["id"] != "lider":
            E.add(("ag:lider", "ag:" + a["id"]))
    por_caso = {c: json.loads((raiz / "historial/dossiers" / c / "evidencia.json").read_text(encoding="utf-8")) for c in CASOS}
    unico, titulo_de = [], {}
    for c, ev in por_caso.items():  # mismo código con otro título: extracto aparte
        for e in ev:
            tit = re.sub(r"\s+", " ", (e.get("referencia") or {}).get("titulo") or e["id"]).strip().lower()
            e["uid"] = e["id"] if titulo_de.setdefault(e["id"], tit) == tit else f"{e['id']}:{c}"
            unico.append({**e, "id": e["uid"]})
    grupo = agrupar(unico)
    for c, nombre in CASOS.items():
        b = raiz / "historial/dossiers" / c
        N["ca:" + c] = dict(t="caso", n=nombre, x="Caso investigado por el equipo.")
        clave = {}
        for e in por_caso[c]:
            r = e.get("referencia") or {}
            tit = re.sub(r"\s+", " ", r.get("titulo") or e["id"]).strip()
            k = "ev:" + grupo[e["uid"]]
            clave[e["id"]] = k
            niv = e.get("nivel_evidencia", "")
            tipo = "leida" if niv.startswith("VERIFICADO") else "dato" if niv == "DATO-USUARIO" else "pista"
            txt = corta(e.get("extracto") or e.get("afirma"), 260)
            txt = "" if comercial(txt) else txt
            url = r.get("url") or ""
            if k in N:
                v = N[k]
                if c not in v["casos"]:
                    v["casos"].append(c)
                if e["uid"] in v["cod"]:
                    continue
                v["cod"].append(e["uid"])
                if tipo == "leida" and v["t"] != "leida" and not v["n"].startswith("Fuente E"):  # manda lo leído
                    v.update(t="leida", x=txt, u=url if url.startswith("https://") and not comercial(url) else "")
                elif tipo == v["t"] and txt and v["x"].count("\n") < 2 and txt not in v["x"] and not v["n"].startswith("Fuente E"):
                    v["x"] += "\n" + txt
                continue
            aut = corta(r.get("autores"), 90)
            if comercial(tit):
                N[k] = dict(t=tipo, n=f"Fuente {e['id']}", x="Nombra una marca o empresa; aquí solo se muestra su código.", a="", u="")
            else:
                N[k] = dict(t=tipo, n=corta(tit, 130), x=txt,
                            a="" if comercial(aut) else f"{aut} ({r.get('anio') or 's. f.'})",
                            u=url if tipo == "leida" and url.startswith("https://") and not comercial(url) else "")
            N[k].update(id=e["id"], cod=[e["uid"]], casos=[c])

        def nota(tipo, pref, i, nombre, texto, obj):
            k = f"{pref}:{c}:{i}"
            if comercial(nombre):
                nombre = f"{pref.upper()} {i}"
            N[k] = dict(t=tipo, n=corta(nombre, 120), x="" if comercial(texto) else corta(texto, 260), casos=[c])
            E.add(("ca:" + c, k))
            for ev in set(re.findall(r"E-\d+", json.dumps(obj, ensure_ascii=False))) & set(clave):
                E.add((k, clave[ev]))
            return k

        def lee(f):
            p = b / "analisis" / f
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

        for i, h in enumerate(lee("acr.json").get("hipotesis", [])):
            nota("hipotesis", "h", h.get("id", i), h.get("texto", ""), h.get("prueba_para_confirmar", ""), h)
        for i, m in enumerate(lee("fmeca.json").get("items", [])):
            nota("modo", "m", m.get("id", i), m.get("modo", ""), m.get("mecanismo", ""), m)
        nodos = lee("arbol.json").get("nodos", [])
        for i, m in enumerate(nodos):
            nota("rama", "r", m.get("id", i), m.get("texto", ""), m.get("nota", ""), m)
        for m in nodos:
            for h in m.get("hijos") or []:
                if f"r:{c}:{h}" in N:
                    E.discard(("ca:" + c, f"r:{c}:{h}"))
                    E.add((f"r:{c}:{m['id']}", f"r:{c}:{h}"))
        for i, m in enumerate(lee("predictivo.json").get("estrategia", [])):
            if isinstance(m, dict):
                nota("etapa", "p", i, str(m.get("etapa") or m.get("nombre") or i), str(m.get("accion") or ""), m)
        dos = json.loads((b / "dossier.json").read_text(encoding="utf-8")).get("secciones", {})
        for s, v in (dos.items() if isinstance(dos, dict) else enumerate(dos)):
            if re.search(r"E-\d+", json.dumps(v, ensure_ascii=False)):
                nom = v.get("titulo") or v.get("nombre") or s if isinstance(v, dict) else s
                nota("seccion", "s", s, str(nom).replace("_", " ").capitalize(), "Sección del informe del caso.", v)
        for t in json.loads((b / "trazabilidad.json").read_text(encoding="utf-8")):
            a = "ag:" + t.get("agente", "").replace("reliability-", "").replace("engineer", "lider")
            if a in N:
                E.add((a, "ca:" + c))
    enlazadas = {x for e in E for x in e}
    for k, v in N.items():
        if k.startswith("ev:"):
            v["sinuso"] = k not in enlazadas
            if v["sinuso"]:
                E.update(("ca:" + c, k) for c in v["casos"])
    return N, sorted(E)


def boveda(N, E, destino):
    carpeta = dict(agente="Agentes", caso="Casos", hipotesis="Hipótesis", modo="Modos de falla", rama="Árbol de fallas",
                   etapa="Predictivo", seccion="Informe", leida="Fuentes leídas", pista="Pistas", dato="Datos aportados")
    nom, usados = {}, Counter()
    for k, v in N.items():
        b = re.sub(r'[\\/:*?"<>|#^\[\]…]', " ", v["n"])
        b = re.sub(r"\s+", " ", f"{v['id']} {b}" if v.get("id") else b).strip()[:80].strip(" .")
        usados[b.lower()] += 1
        nom[k] = b if usados[b.lower()] == 1 else f"{b} ({usados[b.lower()]})"
    sal = {k: [] for k in N}
    for a, b in E:
        sal[a].append(b)
    for k, v in N.items():
        p = Path(destino) / carpeta[v["t"]]
        p.mkdir(parents=True, exist_ok=True)
        L = ["---", f"tipo: {v['t']}", *([f"codigos: {', '.join(v['cod'])}"] if v.get("cod") else []), "---", f"# {v['n']}", ""]
        L += [x.replace("\n", "\n\n") + "\n" for x in (v.get("a"), v.get("x"), v.get("u")) if x]
        if v["t"] == "pista":
            L.append("**Pista: no respalda ninguna afirmación.**")
        if sal[k]:
            L += ["", "## Enlaces", *[f"- [[{nom[x]}]]" for x in sal[k]]]
        (p / f"{nom[k]}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    ob = Path(destino) / ".obsidian"
    ob.mkdir(exist_ok=True)
    col = {"Agentes": 0xF6BD84, "Casos": 0xFFFFFF, "Fuentes leídas": 0x86DCB0, "Pistas": 0x5C7488, "Hipótesis": 0xFF9A85,
           "Modos de falla": 0x8CC6F0, "Árbol de fallas": 0x8CC6F0, "Predictivo": 0x8CC6F0, "Informe": 0x8CC6F0, "Datos aportados": 0xF6BD84}
    (ob / "graph.json").write_text(json.dumps({"colorGroups": [{"query": f'path:"{c}"', "color": {"a": 1, "rgb": v}} for c, v in col.items()]}), encoding="utf-8")


def posiciones(N, E):
    """Posición inicial estable: la calcula Node con la misma librería que usa la página."""
    js = """const fs=require('fs'),vm=require('vm');const c={self:{},setTimeout,clearTimeout,setInterval,clearInterval,Date,performance};c.globalThis=c;c.window=c;vm.createContext(c);
for(const m of ['dispatch','timer','quadtree','force'])vm.runInContext('(function(){'+fs.readFileSync(process.argv[1]+'/d3-'+m+'.min.js','utf8')+'}).call(globalThis)',c);
const D=JSON.parse(fs.readFileSync(0));const d3=c.d3||c.self.d3,n=D.n.map((t,i)=>({t,i})),l=D.e.map(([s,t])=>({source:s,target:t}));l.forEach(q=>{for(const i of [q.source,q.target])n[i].g=(n[i].g||0)+1});
const s=d3.forceSimulation(n).force('l',d3.forceLink(l).distance(38).strength(q=>.5/Math.min(9,Math.max(1,Math.min(q.source.g||1,q.target.g||1))))).force('c',d3.forceManyBody().strength(q=>q.t==='caso'?-1500:-60).distanceMax(700)).force('x',d3.forceX().strength(.035)).force('y',d3.forceY().strength(.075)).stop();
for(let i=0;i<320;i++)s.tick();console.log(JSON.stringify(n.map(q=>[Math.round(q.x),Math.round(q.y)])));"""
    ix = {k: i for i, k in enumerate(N)}
    r = subprocess.run(["node", "-e", js, str(d / "lib")], input=json.dumps({"n": [v["t"] for v in N.values()], "e": [[ix[a], ix[b]] for a, b in E]}),
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


if __name__ == "__main__":
    N, E = construir()
    print(len(N), "notas,", len(E), "enlaces", Counter(v["t"] for v in N.values()))
    if "--boveda" in sys.argv:
        boveda(N, E, sys.argv[sys.argv.index("--boveda") + 1])
    else:
        ix = {k: i for i, k in enumerate(N)}
        pos = posiciones(N, E)
        lista = [[k, v["t"], v["n"], v.get("x", ""), v.get("a", ""), v.get("u", ""), [list(CASOS).index(c) for c in v.get("casos", [])],
                  int(v.get("sinuso", False)), *pos[i], v.get("cod", [])] for i, (k, v) in enumerate(N.items())]
        j = json.dumps({"n": lista, "e": [[ix[a], ix[b]] for a, b in E], "c": list(CASOS.values())}, ensure_ascii=False, separators=(",", ":"))
        html = (d / "plantilla_grafo.html").read_text(encoding="utf-8")
        lib = "\n".join((d / "lib" / f"d3-{m}.min.js").read_text(encoding="utf-8") for m in ("dispatch", "timer", "quadtree", "force"))
        html = html.replace("/*LIB*/", lib).replace("/*GRAFO*/", j.replace("</", "<\\/"))
        (d.parent / "grafo_conocimiento.html").write_text(html, encoding="utf-8")
        print(len(html) // 1024, "KB")
