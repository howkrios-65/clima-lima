"""Saca del repositorio las cifras del tablero vivo. Uso: PYTHONPATH=tools/reliability python docs/agentes/tablero/datos.py <n_pruebas>

Todo se cuenta o se ejecuta: fragmentos, evidencias, fichas y consultas (con su tiempo de búsqueda). Escribe datos.json."""
import collections, datetime, json, re, subprocess, sys, time
from pathlib import Path
from reliability_kit import rag

R = rag.encontrar_raiz()
t0 = time.perf_counter(); idx = rag.construir(R); t_idx = time.perf_counter() - t0
tipos = collections.Counter(f.tipo for f in idx.f)

ROL = {
 "engineer": ("Líder", "dirige", "Recibe tu falla, la reparte y responde. Es el único que habla contigo."),
 "data-auditor": ("Auditor de datos", "datos", "Revisa si las órdenes y registros sirven antes de calcular."),
 "dataset-scout": ("Buscador de datos", "datos", "Busca datos públicos de fallas y vida, con su licencia."),
 "case-historian": ("Historiador", "datos", "Pregunta si esta falla ya ocurrió y guarda los casos."),
 "literature-researcher": ("Investigador", "investiga", "Busca y lee artículos, tesis y libros. No cita lo que no abrió."),
 "standards-researcher": ("Normas", "investiga", "Identifica normas y guías, con su edición verificada o no."),
 "paper-analyst": ("Lector de papers", "investiga", "Lee a fondo una fuente y extrae cifras con su texto literal."),
 "citation-ranker": ("Impacto de fuentes", "investiga", "Ordena fuentes por citas, solo con datos declarados."),
 "replicator": ("Replicador", "investiga", "Redibuja tablas y figuras publicadas con su referencia."),
 "rca-investigator": ("Causa raíz", "analiza", "Arma árbol de fallas, Ishikawa y 5 porqués con evidencia."),
 "life-analyst": ("Vida y Weibull", "analiza", "Calcula vida, censura y tendencia con el kit."),
 "fmeca-rcm": ("FMECA y RCM", "analiza", "Lista modos de falla, riesgo y tareas de mantenimiento."),
 "predictive-analyst": ("Predictivo", "analiza", "Evalúa modelos, vida remanente y visión por computadora."),
 "economics-kpi": ("Costos y KPI", "analiza", "Costo de ciclo de vida, repuestos e indicadores."),
 "integrator": ("Integrador", "entrega", "Une todo en el dossier y pasa las compuertas."),
 "report-writer": ("Redactor", "entrega", "Escribe el informe con la decisión primero."),
 "ux-designer": ("Diseño", "entrega", "Cuida que el informe se lea bien, también en el celular."),
 "evidence-verifier": ("Verificador", "controla", "Intenta refutar cada afirmación antes de entregar."),
 "feedback-learner": ("Aprendiz", "controla", "Convierte tus correcciones en reglas candidatas."),
 "memory-curator": ("Curador", "controla", "Guarda lecciones en cuarentena hasta que las apruebes."),
}
agentes = []
for k, (nombre, grupo, que) in ROL.items():
    t = (R / f".claude/agents/reliability-{k}.md").read_text(encoding="utf-8")
    perfil = "lider" if k == "engineer" else k
    tools = re.search(r"^tools:(.*)$", t, re.M).group(1)
    agentes.append({"id": perfil, "nombre": nombre, "grupo": grupo, "que": que,
        "modelo": "ligero" if re.search(r"^model:\s*haiku", t, re.M) else "completo", "bash": "Bash" in tools,
        "ve": sum(tipos[x] for x in rag.PERFILES[perfil]), "estantes": [x for x in rag.PERFILES[perfil] if tipos[x]]})
assert len(agentes) == len(list((R / ".claude/agents").glob("reliability-*.md"))) == 20

CONS = [("rca-investigator", "drenaje tapado y fuga hacia el rodamiento"), ("fmeca-rcm", "fatiga de contacto por rodadura"),
 ("evidence-verifier", "costo del rodamiento 6310"), ("literature-researcher", "empaquetadura demasiado apretada quema la camisa"),
 ("case-historian", "contaminación del aceite por agua"), ("lider", "beta de Weibull de la bomba P-4501"),
 ("predictive-analyst", "kurtosis como indicador de defecto incipiente"), ("feedback-learner", "regla de no inventar valores ni referencias"),
 ("economics-kpi", "costo por hora de operación"), ("lider", "cotización del dólar hoy"),
 ("life-analyst", "unidades reparables con distinto fin de observación"), ("standards-researcher", "norma de vida nominal de rodamientos ISO 281"),
 ("dataset-scout", "banco de rodamientos hasta la falla XJTU-SY"), ("report-writer", "umbral de alarma P-4501"),
 ("replicator", "muestras por estado del rodamiento CWRU"), ("ux-designer", "botón de modo día y noche")]
cons = []
for perfil, q in CONS:
    ts = []
    for _ in range(5):
        t = time.perf_counter(); o = idx.buscar(q, rag.PERFILES[perfil], 3); ts.append((time.perf_counter() - t) * 1000)
    r = o["resultados"][0] if o["resultados"] else None
    cons.append({"a": perfil, "q": q, "ok": bool(r), "ms": round(sorted(ts)[2], 1), "ruta": r and r["ruta"], "tipo": r and r["tipo"],
                 "loc": r and (r["id"] or r["localizador"])[:60], "pista": bool(r and r["es_pista"]), "cob": r and r["cobertura"]})
NOM = {"bomba_centrifuga": "Bomba centrífuga", "bomba_prensaestopa_rodamientos": "Prensaestopa y rodamientos",
       "chumacera_polea_faja": "Chumacera de polea", "sello_marco_filtro_prensa_elastomeros": "Sello de filtro prensa"}
dos = []
for p in sorted((R / "historial/dossiers").glob("*/evidencia.json")):
    c = collections.Counter(e.get("nivel_evidencia") for e in json.loads(p.read_text(encoding="utf-8")))
    dos.append({"n": NOM.get(p.parent.name, p.parent.name), "texto": c["VERIFICADO-TEXTO"], "resumen": c["VERIFICADO-ABSTRACT"],
                "pista": c["SOLO-SNIPPET"], "nov": c["NO-VERIFICADO"], "dato": c["DATO-USUARIO"], "total": sum(c.values())})
def nf(d, pat="*"): return sum(1 for x in (R / d).rglob(pat) if x.is_file() and x.name != ".gitkeep" and "__pycache__" not in x.parts)
ev = rag.evaluar(R); ev.pop("detalle")
json.dump({"fecha": datetime.date.today().isoformat(), "tipos": tipos, "total": len(idx.f), "indice_s": round(t_idx, 2), "agentes": agentes,
  "consultas": cons, "dossiers": dos, "eval": ev, "pruebas": int(sys.argv[1]),
  "feedback": sum(1 for _ in open(R / "historial/feedback/feedback.jsonl", encoding="utf-8")),
  "commits": int(subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=R, capture_output=True, text=True).stdout),
  "arbol": [["CLAUDE.md", 1, "reglas que no se negocian"], [".claude/agents/", nf(".claude/agents", "*.md"), "fichas"], ["knowledge/", nf("knowledge"), "protocolos y métodos"],
            ["historial/dossiers/", nf("historial/dossiers"), "casos investigados"], ["tools/reliability/", nf("tools/reliability", "*.py"), "kit de cálculo y pruebas"], ["docs/", nf("docs"), "mapas y presentaciones"]]},
  open(Path(__file__).with_name("datos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
