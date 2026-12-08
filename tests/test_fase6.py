"""Tests de la Fase 6: primitivas intercambiables, perfiles (crypto-agility), firma híbrida, protocolo,
capa de registro, escenarios HNDL y red local."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag

from cryptoserac.hybrid import perfiles as pf
from cryptoserac.hybrid import primitivas as pr
from cryptoserac.hybrid import protocolo as P
from cryptoserac.hybrid import qday, red

RAIZ = Path(__file__).resolve().parent.parent
ACTIVO, PERFILES = pf.cargar()
HAY_HQC = pr.disponible("HQC-192")
con_hqc = pytest.mark.skipif(not HAY_HQC, reason="hace falta liboqs con HQC (python scripts/instalar_liboqs.py)")
DISPONIBLES = [p for p in ("clasico", "A", "B", "C") if PERFILES[p].disponible]


@pytest.fixture(scope="module")
def identidad():
    return pr.IdentidadHibrida.generar()


@pytest.fixture(scope="module")
def servidor(identidad):
    return P.Servidor(identidad, PERFILES)


def _handshake(pid, identidad, servidor, chuleta=None):
    cli = P.Cliente(PERFILES[pid], identidad.publica(), chuleta)
    sh, s_srv = servidor.responder(cli.hola())
    return cli.terminar(sh), s_srv


# ---------------------------------------------------------------------------
# Primitivas
# ---------------------------------------------------------------------------
TAMANOS = {"X25519": (32, 32, 32), "P-384": (97, 97, 48), "ML-KEM-768": (1184, 1088, 32),
           "ML-KEM-1024": (1568, 1568, 32), "HQC-192": (4514, 8978, 32)}


@pytest.mark.parametrize("nombre", list(TAMANOS))
def test_kem_ida_y_vuelta_y_tamanos(nombre):
    if not pr.disponible(nombre):
        pytest.skip(f"{nombre} no disponible")
    k = pr.kem(nombre)
    pk, sk = k.keygen()
    ss, ct = k.encaps(pk)
    assert k.decaps(sk, ct) == ss
    assert (len(pk), len(ct), len(ss)) == TAMANOS[nombre]
    assert k.tamanos == dict(zip(("pk", "ct", "ss"), TAMANOS[nombre], strict=True))


def test_punto_p384_fuera_de_la_curva_se_rechaza():
    k = pr.kem("P-384")
    pk, _ = k.keygen()
    malo = bytearray(pk)
    malo[-1] ^= 1                                   # casi seguro deja el punto fuera de la curva
    with pytest.raises(pr.ErrorPrimitiva):
        k.encaps(bytes(malo))


def test_ek_mlkem_no_valida_se_rechaza():
    with pytest.raises(pr.ErrorPrimitiva):
        pr.kem("ML-KEM-768").encaps(b"\xff" * 1184)    # coeficientes >= q: falla la comprobación de FIPS 203


def test_kem_desconocido():
    with pytest.raises(pr.ErrorPrimitiva):
        pr.kem("RSA-512")


@con_hqc
@pytest.mark.parametrize("nombre", ["ML-KEM-768", "ML-KEM-1024"])
def test_nuestro_mlkem_interopera_con_liboqs(nombre):
    """Nuestro ML-KEM (Fase 3) y el de liboqs se entienden en los dos sentidos."""
    oqs = pr._oqs()
    nuestro = pr.kem(nombre)
    with oqs.KeyEncapsulation(nombre) as ref:
        pk = ref.generate_keypair()
        ss, ct = nuestro.encaps(bytes(pk))
        assert ref.decap_secret(ct) == ss
    pk, sk = nuestro.keygen()
    with oqs.KeyEncapsulation(nombre) as ref:
        ct, ss = ref.encap_secret(pk)
    assert nuestro.decaps(sk, bytes(ct)) == bytes(ss)


def test_campos_ida_y_vuelta_y_errores():
    datos = pr.campos(b"a", b"", bytes(300))
    assert pr.leer_campos(datos, 3) == [b"a", b"", bytes(300)]
    assert pr.leer_todos(datos) == [b"a", b"", bytes(300)]
    for malo, n in ((datos + b"x", 3), (datos[:-1], 3), (datos, 4)):
        with pytest.raises(pr.ErrorPrimitiva):
            pr.leer_campos(malo, n)


# ---------------------------------------------------------------------------
# Firma híbrida
# ---------------------------------------------------------------------------
def test_firma_hibrida_valida_y_mensaje_cambiado(identidad):
    pub = identidad.publica()
    f = identidad.firmar(b"hola")
    pub.verificar(b"hola", f)
    assert pub.comprobar(b"adios", f) == {"ECDSA P-384": False, "ML-DSA-65": False}
    with pytest.raises(pr.ErrorPrimitiva):
        pub.verificar(b"adios", f)


def test_media_firma_tras_qday_se_rechaza(identidad):
    """ECDSA buena (el atacante tiene la clave gracias a Shor) + ML-DSA inventada → rechazada."""
    f = qday.falsificar_firma_tras_qday(identidad, b"soy el servidor")
    assert identidad.publica().comprobar(b"soy el servidor", f) == {"ECDSA P-384": True, "ML-DSA-65": False}
    with pytest.raises(pr.ErrorPrimitiva):
        identidad.publica().verificar(b"soy el servidor", f)


def test_publica_hibrida_se_serializa(identidad):
    pub = identidad.publica()
    assert pr.PublicaHibrida.decodificar(pub.codificar()) == pub
    assert (len(pub.ecdsa), len(pub.mldsa)) == (97, 1952)


# ---------------------------------------------------------------------------
# Perfiles (crypto-agility)
# ---------------------------------------------------------------------------
def test_config_tiene_los_perfiles_del_enunciado():
    assert PERFILES["A"].kems == ("X25519", "ML-KEM-768")
    assert PERFILES["B"].kems == ("P-384", "ML-KEM-1024")
    assert PERFILES["C"].kems == ("P-384", "HQC-192")
    assert PERFILES["clasico"].kems == ("X25519",)
    assert ACTIVO in PERFILES


def test_cambiar_de_perfil_es_cambiar_una_linea(tmp_path):
    copia = tmp_path / "perfil.toml"
    shutil.copy(pf.RUTA, copia)
    pf.cambiar_activo(copia, "A")
    antes = copia.read_text(encoding="utf-8").splitlines()
    viejo, nuevo = pf.cambiar_activo(copia, "C")
    despues = copia.read_text(encoding="utf-8").splitlines()
    cambiadas = [(a, d) for a, d in zip(antes, despues, strict=True) if a != d]
    assert cambiadas == [('activo = "A"', 'activo = "C"')] and (viejo, nuevo) == cambiadas[0]
    assert pf.activo(copia).id == "C"


def test_perfil_inexistente_no_estropea_el_fichero(tmp_path):
    copia = tmp_path / "perfil.toml"
    shutil.copy(pf.RUTA, copia)
    original = copia.read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        pf.cambiar_activo(copia, "Z")
    assert copia.read_text(encoding="utf-8") == original


def test_toml_con_kem_desconocido_se_rechaza(tmp_path):
    malo = tmp_path / "malo.toml"
    malo.write_text('activo = "X"\n[perfiles.X]\nkems = ["X25519", "NTRU-9000"]\n', encoding="utf-8")
    with pytest.raises(ValueError):
        pf.cargar(malo)


# ---------------------------------------------------------------------------
# Handshake y claves
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("pid", DISPONIBLES)
def test_handshake_ambos_lados_mismas_claves(pid, identidad, servidor):
    s_cli, s_srv = _handshake(pid, identidad, servidor)
    assert s_cli.perfil == s_srv.perfil == pid
    assert s_srv.recibir.descifrar(s_cli.enviar.cifrar(b"hola")) == b"hola"
    assert s_cli.recibir.descifrar(s_srv.enviar.cifrar(b"adios")) == b"adios"


def test_hkdf_ata_las_claves_al_transcript():
    s = os.urandom(64)
    assert P.derivar_claves(s, b"ch", b"sh") != P.derivar_claves(s, b"ch", b"sh2")
    assert P.derivar_claves(s, b"ch", b"sh") == P.derivar_claves(s, b"ch", b"sh")


def test_combinador_necesita_todos_los_secretos():
    a, b_ = os.urandom(32), os.urandom(32)
    buena = P.derivar_claves(P.combinar([a, b_]), b"ch", b"sh")
    assert P.derivar_claves(P.combinar([a, bytes(32)]), b"ch", b"sh") != buena
    assert P.derivar_claves(P.combinar([bytes(32), b_]), b"ch", b"sh") != buena


def test_claves_efimeras_distintas_en_cada_sesion(identidad):
    c1, c2 = P.Cliente(PERFILES["A"], identidad.publica()), P.Cliente(PERFILES["A"], identidad.publica())
    assert c1.ch.pks != c2.ch.pks


# ---------------------------------------------------------------------------
# Capa de registro
# ---------------------------------------------------------------------------
def test_registro_manipulado_o_repetido_se_rechaza(identidad, servidor):
    s_cli, s_srv = _handshake("A", identidad, servidor)
    c1 = s_cli.enviar.cifrar(b"transferir 10 EUR")
    c1_mal = bytearray(c1)
    c1_mal[0] ^= 1
    with pytest.raises(InvalidTag):
        s_srv.recibir.descifrar(bytes(c1_mal))                # un bit cambiado
    s_cli2, s_srv2 = _handshake("A", identidad, servidor)
    c = s_cli2.enviar.cifrar(b"uno")
    assert s_srv2.recibir.descifrar(c) == b"uno"
    with pytest.raises(InvalidTag):
        s_srv2.recibir.descifrar(c)                           # repetido: la secuencia ya avanzó


def test_nonces_nunca_se_repiten():
    canal = P.Canal(os.urandom(32), os.urandom(12))
    nonces = set()
    for _ in range(1000):
        nonces.add(canal._nonce())
        canal.cifrar(b"x")
    assert len(nonces) == 1000


def test_tramas_ida_y_vuelta():
    flujo = P.trama(1, b"abc") + P.trama(23, b"") + P.trama(2, bytes(300))
    assert P.leer_tramas(flujo) == [(1, b"abc"), (23, b""), (2, bytes(300))]
    assert P.leer_tramas(flujo[:-1]) == [(1, b"abc"), (23, b"")]   # trama incompleta: se ignora


# ---------------------------------------------------------------------------
# Autenticación: hombre en medio, impostor, downgrade
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("posicion", [5, 40, 60, -100, -5])
def test_cambiar_cualquier_byte_del_server_hello_se_detecta(posicion, identidad, servidor):
    cli = P.Cliente(PERFILES["A"], identidad.publica())
    sh, _ = servidor.responder(cli.hola())
    mal = bytearray(sh)
    mal[posicion] ^= 1
    with pytest.raises(P.ErrorProtocolo):
        cli.terminar(bytes(mal))


def test_servidor_impostor_se_detecta(identidad):
    cli = P.Cliente(PERFILES["A"], identidad.publica())
    sh, _ = P.Servidor(pr.IdentidadHibrida.generar(), PERFILES).responder(cli.hola())
    with pytest.raises(P.ErrorProtocolo, match="firma"):
        cli.terminar(sh)


def test_downgrade_a_clasico_se_detecta_por_la_firma(identidad, servidor):
    cli = P.Cliente(PERFILES["A"], identidad.publica())
    rebajado = P.ClientHello("clasico", cli.ch.aleatorio, cli.ch.pks[:1]).codificar()
    sh, _ = servidor.responder(rebajado)                      # el servidor acepta "clasico"...
    with pytest.raises(P.ErrorProtocolo, match="firma"):      # ...pero el cliente lo pilla
        cli.terminar(sh)


def test_servidor_que_no_acepta_un_perfil(identidad):
    solo_a = P.Servidor(identidad, {"A": PERFILES["A"]})
    cli = P.Cliente(PERFILES["clasico"], identidad.publica())
    with pytest.raises(P.ErrorProtocolo, match="no admitido"):
        solo_a.responder(cli.hola())


def test_client_hello_mal_formado(servidor):
    for malo in (b"", b"\x01" + bytes(10), bytes([P.VERSION]) + pr.campos(b"A", bytes(32), bytes(32))):
        with pytest.raises(P.ErrorProtocolo):
            servidor.responder(malo)


# ---------------------------------------------------------------------------
# HNDL: grabaciones reales por sockets y los tres escenarios
# ---------------------------------------------------------------------------
MENSAJES = ["la clave es serac", "y el pin 1234"]


@pytest.fixture(scope="module")
def grabaciones(identidad, servidor):
    chuleta = qday.Chuleta()
    salida = {}
    for pid in DISPONIBLES:
        s = red.sesion_grabada(PERFILES[pid], MENSAJES, lambda t: t.upper(), servidor, identidad.publica(), chuleta)
        flujos = {d: b"".join(x for _, sentido, x in s["trozos"] if sentido == d) for d in ("c2s", "s2c")}
        salida[pid] = (s, qday.analizar(flujos))
    return chuleta, salida


def test_sesion_por_sockets(grabaciones):
    _, g = grabaciones
    for s, _ in g.values():
        assert s["conversacion"] == [(m, m.upper()) for m in MENSAJES]
        assert s["servidor"].error is None


def test_el_espia_no_ve_texto_en_claro(grabaciones):
    _, g = grabaciones
    for s, _ in g.values():
        crudo = b"".join(d for _, _, d in s["trozos"])
        assert b"serac" not in crudo and b"SERAC" not in crudo


ESPERADO = {"qday": {"clasico": True, "A": False, "B": False, "C": False},
            "cae_mlkem": {"clasico": True, "A": True, "B": True, "C": False}}


@pytest.mark.parametrize("escenario", list(ESPERADO))
def test_matriz_hndl(escenario, grabaciones):
    chuleta, g = grabaciones
    rotos = qday.ESCENARIOS[escenario][1]
    for pid, (_, grab) in g.items():
        r = qday.ataque(grab, PERFILES, qday.Oraculo(chuleta, rotos))
        assert r["exito"] is ESPERADO[escenario][pid], (escenario, pid)
        if r["exito"]:
            assert r["cliente"] == MENSAJES and r["servidor"] == [m.upper() for m in MENSAJES]


def test_oraculo_solo_rompe_lo_de_su_escenario():
    o = qday.Oraculo(qday.Chuleta(), qday.CLASICOS)
    with pytest.raises(qday.NoSeRompe, match="retículos"):
        o.romper("ML-KEM-768", b"")
    with pytest.raises(qday.NoSeRompe, match="códigos"):
        o.romper("HQC-192", b"")


# ---------------------------------------------------------------------------
# Demo completa, imágenes y escena
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def run_fase6(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fase6")
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp), "COLUMNS": "200"}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "6", "--rapido"],
                       capture_output=True, text=True, cwd=RAIZ, timeout=300, env=env)
    return r, tmp


def test_run_fase6(run_fase6):
    r, tmp = run_fase6
    assert r.returncode == 0, r.stdout + r.stderr
    assert "DESCIFRADO" in r.stdout and "SEGURO" in r.stdout and "downgrade" in r.stdout
    d = json.loads((tmp / "fase6.json").read_text(encoding="utf-8"))
    assert all(a["detectado"] for a in d["firma"]["ataques"].values())
    for esc, fila in ESPERADO.items():
        for pid, exito in fila.items():
            if pid in d["escenarios"][esc]["resultados"]:
                assert d["escenarios"][esc]["resultados"][pid]["exito"] is exito
    for f in ("fase6_hndl.png", "fase6_perfiles.png", "fase6_captura_A.jsonl"):
        assert (tmp / f).exists(), f
    if HAY_HQC:
        assert d["una_linea"]["exito_antes"] and not d["una_linea"]["exito_despues"]
        assert (tmp / "fase6_una_linea.png").exists()


def test_la_demo_no_toca_tu_config(run_fase6):
    assert pf.cargar() == (ACTIVO, PERFILES)


def test_escena_dibuja_todas_las_partes(run_fase6):
    from demo.scenes import fase_6 as esc

    _, tmp = run_fase6
    d = json.loads((tmp / "fase6.json").read_text(encoding="utf-8"))
    tam = (esc.ANCHO, esc.ALTO)
    assert esc.ParteChat(d).dibujar(2.0).size == tam
    assert esc.ParteMatriz(d).dibujar(8).size == tam
    if d["una_linea"]:
        assert esc.ParteUnaLinea(d).dibujar(5.0).size == tam
    assert esc.escena(d).fase == 6
