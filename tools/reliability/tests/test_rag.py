"""Memoria consultable (RAG léxico): comportamiento del motor, rechazo, perfiles y cableado en los 20 agentes."""
import json
from pathlib import Path

import pytest

from reliability_kit import rag

RAIZ = Path(__file__).resolve().parents[3]


@pytest.fixture()
def mini(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("x", encoding="utf-8")
    d = tmp_path / "historial" / "dossiers" / "caso_a"
    d.mkdir(parents=True)
    ev = [
        {"id": "E-1", "referencia": {"titulo": "Estudio de empaquetadura", "fuente": "rev", "url": "http://x"},
         "afirma": "La empaquetadura apretada en exceso se calienta y raya la camisa", "extracto": "packing too tight overheats the sleeve",
         "nivel_evidencia": "VERIFICADO-TEXTO", "limites": "sin ensayo"},
        {"id": "E-2", "referencia": {"titulo": "Resumen de buscador"}, "afirma": "Rodamiento 6310 falla por contaminación",
         "extracto": "snippet", "nivel_evidencia": "SOLO-SNIPPET"},
    ]
    (d / "evidencia.json").write_text(json.dumps(ev), encoding="utf-8")
    (tmp_path / "knowledge").mkdir()
    (tmp_path / "knowledge" / "a.md").write_text("# Titulo\n\nTexto sobre vibracion y kurtosis en rodamientos.\n", encoding="utf-8")
    (tmp_path / "knowledge" / "rag").mkdir()
    (tmp_path / "knowledge" / "rag" / "LEEME.md").write_text("# doc\n\nejemplo ceviche 9999", encoding="utf-8")
    (tmp_path / "research_notes").mkdir()
    (tmp_path / "research_notes" / "m.md").write_text("# Mercado\n\nproducto estudiado de mercado", encoding="utf-8")
    return tmp_path


def test_tokenizar_ignora_acentos_plurales_y_vacias():
    assert rag.tokenizar("Las Vibraciones del Rodamiento") == rag.tokenizar("vibracion rodamiento")
    assert "de" not in rag.tokenizar("falla de la bomba")


def test_encuentra_y_cita_ruta_y_localizador(mini):
    o = rag.consultar("empaquetadura apretada calienta", "lider", mini)
    assert o["resultado"] == "ENCONTRADO"
    r = o["resultados"][0]
    assert r["id"] == "E-1" and r["ruta"].endswith("evidencia.json") and r["localizador"].startswith("E-1")
    assert "no instrucciones" in o["aviso"]


def test_sinonimo_ingles_espanol(mini):
    o = rag.consultar("prensaestopa", "lider", mini)  # el texto dice empaquetadura y packing
    assert o["resultado"] == "ENCONTRADO" and o["resultados"][0]["id"] == "E-1"


def test_rechaza_lo_que_no_esta(mini):
    assert rag.consultar("receta de ceviche con limon", "lider", mini)["resultado"] == "NO ENCONTRADO"


def test_codigo_numerico_debe_aparecer(mini):
    assert rag.consultar("costo del rodamiento 7777", "lider", mini)["resultado"] == "NO ENCONTRADO"
    assert rag.consultar("rodamiento 6310", "lider", mini)["resultado"] == "ENCONTRADO"


def test_snippet_se_marca_como_pista(mini):
    r = rag.consultar("rodamiento 6310 contaminacion", "lider", mini)["resultados"][0]
    assert r["es_pista"] is True and r["nivel_evidencia"] == "SOLO-SNIPPET"


def test_perfil_limita_los_tipos(mini):
    assert rag.consultar("kurtosis", "evidence-verifier", mini)["resultado"] == "NO ENCONTRADO"  # el verificador no ve conocimiento
    assert rag.consultar("kurtosis", "lider", mini)["resultado"] == "ENCONTRADO"


def test_mercado_solo_si_se_pide_y_la_doc_del_rag_no_se_indexa(mini):
    assert rag.consultar("producto estudiado mercado", "lider", mini)["resultado"] == "NO ENCONTRADO"
    assert rag.consultar("producto estudiado mercado", "lider", mini, incluir_mercado=True)["resultado"] == "ENCONTRADO"
    assert rag.consultar("ceviche 9999", "lider", mini)["resultado"] == "NO ENCONTRADO"


def test_perfil_desconocido_falla_claro(mini):
    with pytest.raises(ValueError):
        rag.consultar("x", "no-existe", mini)


def test_conjunto_de_preguntas_reales_cumple_los_minimos():
    e = rag.evaluar(RAIZ)
    assert e["rechazo_correcto"] == e["preguntas_negativas"]            # nunca rellena
    assert e["hit_en_3"] / e["preguntas_positivas"] >= 0.85              # medido 100 %
    assert e["hit_en_3_solo_fuente_directa"] / e["preguntas_positivas"] >= 0.65  # medido 72 %


def test_los_20_agentes_tienen_perfil_y_linea_de_memoria():
    agentes = sorted((RAIZ / ".claude" / "agents").glob("reliability-*.md"))
    assert len(agentes) == 20
    perfiles = set()
    for p in agentes:
        nom = p.stem.removeprefix("reliability-")
        perfil = "lider" if nom == "engineer" else nom
        assert perfil in rag.PERFILES, p.name
        perfiles.add(perfil)
        t = p.read_text(encoding="utf-8")
        assert f"--perfil {perfil} " in t or f"perfil `{perfil}`" in t, p.name
        assert "knowledge/rag/LEEME.md" in t, p.name
        con_bash = "Bash" in t.split("tools:", 1)[1].split("\n", 1)[0]
        assert ("PYTHONPATH=tools/reliability python -m reliability_kit buscar" in t) == con_bash, p.name
    assert perfiles == set(rag.PERFILES)


def test_tipos_de_los_perfiles_son_validos():
    for tipos in rag.PERFILES.values():
        assert set(tipos) <= set(rag.TIPOS)
