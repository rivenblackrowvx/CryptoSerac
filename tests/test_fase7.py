# ruff: noqa: E501  (el fixture es salida REAL de ProVerif, con sus líneas largas)
"""Tests de la Fase 7: modelo ProVerif del handshake v2 y su runner.

- El intérprete se prueba con un trozo REAL de salida de ProVerif (escenario solo_ecdsa_qday): no hace falta
  ProVerif para eso.
- Los escenarios se ejecutan de verdad si ProVerif está instalado (marca `proverif`).
- Un test de MUTACIÓN comprueba que el modelo no es "demasiado optimista": si la firma no cubriera el
  ClientHello, ProVerif tiene que encontrar un ataque.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from cryptoserac.formal import demo, runner

RAIZ = Path(__file__).resolve().parent.parent
hay_proverif = runner.binario() is not None
con_proverif = pytest.mark.skipif(not hay_proverif,
                                  reason="ProVerif no instalado (python scripts/instalar_proverif.py)")

SALIDA_REAL = """\
A more detailed output of the traces is available with
  set traceDisplay = long.

new skc: sk_ecdsa creating skc_2 at {1}

new skq: sk_mldsa creating skq_2 at {2}

out(c, (~M,~M_1)) with ~M = pk_e(skc_2), ~M_1 = pk_q(skq_2) at {3}

new x: exponente creating x_2 at {9} in copy a

new skK: kem_sk creating skK_2 at {10} in copy a

new rc: nonce creating rc_3 at {11} in copy a

out(c, (~M_2,~M_3,~M_4,~M_5)) with ~M_2 = PA, ~M_3 = rc_3, ~M_4 = exp(g,x_2), ~M_5 = kem_pk_de(MLKEM,skK_2) at {14} in copy a

in(c, (a_1,g,kem_ct_de(MLKEM,~M_5,a_2),firmar_e(((~M_2,~M_3,~M_4,~M_5),(a_1,g,kem_ct_de(MLKEM,~M_5,a_2))),shor_ecdsa(~M)),a_3)) with kem_ct_de(MLKEM,~M_5,a_2) = kem_ct_de(MLKEM,kem_pk_de(MLKEM,skK_2),a_2), firmar_e(((~M_2,~M_3,~M_4,~M_5),(a_1,g,kem_ct_de(MLKEM,~M_5,a_2))),shor_ecdsa(~M)) = firmar_e(((PA,rc_3,exp(g,x_2),kem_pk_de(MLKEM,skK_2)),(a_1,g,kem_ct_de(MLKEM,kem_pk_de(MLKEM,skK_2),a_2))),skc_2) at {15} in copy a

event ClienteAcepta((PA,rc_3,exp(g,x_2),kem_pk_de(MLKEM,skK_2)),(a_1,g,kem_ct_de(MLKEM,kem_pk_de(MLKEM,skK_2),a_2))) at {23} in copy a

out(c, ~M_6) with ~M_6 = cifrar(secretoC,hkdf(exp(g,x_2),kem_ss_de(MLKEM,kem_pk_de(MLKEM,skK_2),a_2),((PA,rc_3,exp(g,x_2),kem_pk_de(MLKEM,skK_2)),(a_1,g,kem_ct_de(MLKEM,kem_pk_de(MLKEM,skK_2),a_2))))) at {24} in copy a

The attacker has the message descifrar(~M_6,hkdf(~M_4,kem_ss_de(MLKEM,~M_5,a_2),((PA,~M_3,~M_4,~M_5),(a_1,g,kem_ct_de(MLKEM,~M_5,a_2))))) = secretoC.
A trace has been found.
RESULT not attacker(secretoC[]) is false.
-- Query inj-event(ClienteAcepta(ch_2,sh_2)) ==> inj-event(ServidorEnvia(ch_2,sh_2)) in process 1.
RESULT inj-event(ClienteAcepta(ch_2,sh_2)) ==> inj-event(ServidorEnvia(ch_2,sh_2)) is true.
RESULT (even event(ClienteAcepta(ch_2,sh_2)) ==> event(ServidorEnvia(ch_2,sh_2)) is true.)
"""


def test_interpretar_salida_real():
    res = runner.interpretar(SALIDA_REAL)
    assert [(r["propiedad"], r["valor"]) for r in res] == [("secreto", "false"), ("autenticación", "true")]
    traza = res[0]["traza"]
    assert traza[-1].startswith("The attacker has the message") and any(ln.startswith("in(c,") for ln in traza)
    assert res[1]["traza"] == []                # lo que se cumple no trae traza


def test_traza_como_diagrama():
    pasos = demo.pasos_traza(runner.interpretar(SALIDA_REAL)[0]["traza"])
    assert [(p["de"], p["a"]) for p in pasos] == [("cliente", "atacante"), ("atacante", "cliente"),
                                                   ("cliente", "atacante"), ("atacante", "atacante")]
    assert pasos[1]["falsifica_ecdsa"]                       # la firma ECDSA sale de shor_ecdsa(...)
    assert "perfil A" in pasos[0]["texto"]
    texto = "\n".join(demo.resumir_traza(runner.interpretar(SALIDA_REAL)[0]["traza"]))
    assert texto.startswith("1. ") and "lee secretoC" in texto


def test_escenarios_bien_definidos():
    nombres = [e.nombre for e in runner.ESCENARIOS]
    assert len(set(nombres)) == len(nombres) == 9
    for e in runner.ESCENARIOS:
        texto = e.fichero.read_text(encoding="utf-8")
        assert texto.count("query ") == len(e.esperado), e.nombre   # una consulta por propiedad esperada
    assert (runner.AQUI / "primitivas.pvl").exists()


def test_esperados_cuentan_la_historia_correcta():
    esp = {e.nombre: dict(e.esperado) for e in runner.ESCENARIOS}
    assert esp["handshake"] == esp["hibrido_qday"] == esp["perfil_c"] == esp["downgrade"] == {
        "secreto": True, "autenticación": True}
    assert esp["clasico_qday"] == {"secreto": False, "autenticación": True}   # la firma no salva del HNDL
    assert esp["kem_roto"]["secreto"] and not esp["ambos_rotos"]["secreto"]
    assert esp["sin_firma"] == esp["solo_ecdsa_qday"] == {"secreto": False, "autenticación": False}


def test_el_modelo_sigue_al_protocolo_v2():
    """Lo que el modelo dice del handshake tiene que estar también en el código de la Fase 6."""
    pvl = (runner.AQUI / "primitivas.pvl").read_text(encoding="utf-8")
    assert "let ch = (p, rc, exp(g, x), kem_pk_de(f, skK))" in pvl          # el perfil va en el ClientHello
    assert "firmar_e((ch, sh), skc), firmar_q((ch, sh), skq)" in pvl         # se firma TODO el transcript
    from cryptoserac.hybrid import protocolo as P

    ch_a = P.ClientHello("A", bytes(32), [bytes(32), bytes(1184)]).codificar()
    ch_cl = P.ClientHello("clasico", bytes(32), [bytes(32)]).codificar()
    assert P.ClientHello.perfil_de(ch_a) == "A"                               # en el código, igual: el perfil
    assert P.a_firmar(ch_a, b"sh") != P.a_firmar(ch_cl, b"sh")                # viaja en lo que se firma


@con_proverif
@pytest.mark.proverif
@pytest.mark.parametrize("esc", runner.ESCENARIOS, ids=lambda e: e.nombre)
def test_proverif_da_lo_esperado(esc):
    r = runner.verificar(esc)
    assert len(r["filas"]) == len(esc.esperado)
    for f in r["filas"]:
        assert f["como_esperabamos"], f"{esc.nombre}: {f['propiedad']} = {f['valor']}"
        if not f["cumple"]:
            assert f["traza"], "un ataque debe venir con su traza"


@con_proverif
@pytest.mark.proverif
def test_mutante_firma_sin_client_hello(tmp_path):
    """Mutación: el servidor firma solo su ServerHello (sin el ClientHello). Con Shor, el atacante cambia la
    parte clásica del ClientHello y el servidor firma igual: la autenticación TIENE que caer."""
    pvl = (runner.AQUI / "primitivas.pvl").read_text(encoding="utf-8")
    for viejo, nuevo in (("firmar_e((ch, sh), skc), firmar_q((ch, sh), skq)", "firmar_e(sh, skc), firmar_q(sh, skq)"),
                         ("verificar_e(s1, (ch, sh), pkc)", "verificar_e(s1, sh, pkc)"),
                         ("verificar_q(s2, (ch, sh), pkq)", "verificar_q(s2, sh, pkq)")):
        assert viejo in pvl
        pvl = pvl.replace(viejo, nuevo)
    (tmp_path / "mutante.pvl").write_text(pvl, encoding="utf-8")
    r = subprocess.run([str(runner.binario()), "-lib", str(tmp_path / "mutante"),
                        str(runner.AQUI / "hibrido_qday.pv")], capture_output=True, text=True, timeout=300)
    res = {x["propiedad"]: x["valor"] for x in runner.interpretar(r.stdout)}
    assert res["autenticación"] == "false"
    assert res["secreto"] == "true"            # el secreto aguanta: ML-KEM sigue sano y la pk va al cliente


@con_proverif
@pytest.mark.proverif
def test_run_fase7(tmp_path):
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp_path), "COLUMNS": "200"}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "7"], capture_output=True, text=True,
                       cwd=RAIZ, timeout=600, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads((tmp_path / "fase7.json").read_text(encoding="utf-8"))
    assert d["todo_como_esperado"] and d["n_escenarios"] == 9 and d["n_propiedades"] == 16
    for f in ("fase7_tabla.png", "fase7_ataque.png", "fase7_ataque_qday.png", "fase7_salidas/downgrade.txt"):
        assert (tmp_path / f).exists(), f
