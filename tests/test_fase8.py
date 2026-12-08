"""Fase 8 · Escáner de inventario criptográfico (CBOM).

Lo más importante va primero: la lista blanca. Si un objetivo no está en config/allowed_hosts.toml, el escáner
no puede abrir ni un socket. Después: el semáforo (coherente con el ranking de la Fase 1), el parser de KEXINIT
de SSH contra un servidor falso, los ficheros (sin leer nunca una clave privada), el CBOM CycloneDX y la demo
completa antes / después contra el laboratorio local.
"""

from __future__ import annotations

import json
import os
import socket
import struct
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from cryptoserac.investigacion.datos import RANKING
from cryptoserac.rutas import RAIZ
from cryptoserac.scanner import cbom, ficheros, ssh, tls
from cryptoserac.scanner import clasificar as C
from cryptoserac.scanner import laboratorio as L
from cryptoserac.scanner import listablanca as LB

HAY_LAB = L.disponible() is None
_SIN_BINARIOS = pytest.mark.skipif(not HAY_LAB, reason=f"laboratorio no disponible: {L.disponible()}")


def sin_lab(f):
    """Levanta servidores locales (sshd sin root): marca "laboratorio", que la CI excluye (las VMs no lo permiten)."""
    return pytest.mark.laboratorio(_SIN_BINARIOS(f))


def _lista(tmp_path: Path, texto: str) -> LB.ListaBlanca:
    ruta = tmp_path / "allowed_hosts.toml"
    ruta.write_text(texto, encoding="utf-8")
    return LB.cargar(ruta)


MIA = """
[[objetivo]]
nombre = "mio"
host = "127.0.0.1"
puerto = 2222
tipo = "ssh"
"""


# ---------------------------------------------------------------------------
# Lista blanca
# ---------------------------------------------------------------------------
def test_config_real_solo_tiene_mis_hosts():
    lista = LB.cargar()
    assert lista.objetivos, "la lista blanca no puede estar vacía en el repo (el laboratorio vive ahí)"
    for o in lista.objetivos:
        assert o.tipo in LB.TIPOS
        if o.laboratorio:
            assert o.host == "127.0.0.1"


def test_exigir_rechaza_lo_que_no_esta(tmp_path):
    lista = _lista(tmp_path, MIA)
    lista.exigir("127.0.0.1", 2222, "ssh")
    for host, puerto, tipo in (("127.0.0.1", 22, "ssh"), ("127.0.0.1", 2222, "tls"), ("8.8.8.8", 2222, "ssh"),
                               ("example.com", 443, "tls")):
        with pytest.raises(LB.NoPermitido):
            lista.exigir(host, puerto, tipo)


@pytest.mark.parametrize("host", ["192.168.1.0/24", "*.ejemplo.es", "10.0.0.1, 10.0.0.2", ""])
def test_no_admite_rangos_ni_comodines(tmp_path, host):
    with pytest.raises(ValueError):
        _lista(tmp_path, MIA.replace('"127.0.0.1"', f'"{host}"'))


def test_tipo_y_puerto_validados(tmp_path):
    with pytest.raises(ValueError):
        _lista(tmp_path, MIA.replace('"ssh"', '"smtp"'))
    with pytest.raises(ValueError):
        _lista(tmp_path, MIA.replace("2222", "70000"))


@pytest.mark.parametrize("sonda", [tls.sondear, ssh.sondear])
def test_sondas_no_tocan_la_red_si_no_esta_permitido(tmp_path, monkeypatch, sonda):
    """La comprobación va ANTES de cualquier socket o subproceso: si no, no vale."""
    def prohibido(*a, **k):
        raise AssertionError("¡se intentó salir a la red con un objetivo no permitido!")

    monkeypatch.setattr(socket, "create_connection", prohibido)
    monkeypatch.setattr(subprocess, "run", prohibido)
    with pytest.raises(LB.NoPermitido):
        sonda(_lista(tmp_path, MIA), "ajeno", "scanme.nmap.org", 22)


def test_laboratorio_exige_loopback(tmp_path):
    lista = _lista(tmp_path, MIA.replace("2222", "18443").replace('"ssh"', '"tls"')
                   .replace('"127.0.0.1"', '"192.168.1.10"') + "laboratorio = true\n" + MIA.replace(
                       "2222", "22299") + "laboratorio = true\n")
    with pytest.raises(ValueError, match="127.0.0.1"):
        L.Laboratorio(lista, "antes")


# ---------------------------------------------------------------------------
# Semáforo
# ---------------------------------------------------------------------------
def test_semaforo_coherente_con_el_ranking_de_la_fase1():
    """Cuando una regla cita el ranking, el color tiene que ser el del ranking (una sola fuente de verdad)."""
    casos = [C.grupo("X25519MLKEM768"), C.grupo("secp256r1"), C.grupo("x25519"), C.grupo("secp384r1"),
             C.ssh_kex("mlkem768x25519-sha256"), C.ssh_kex("curve25519-sha256"), C.ssh_kex("ecdh-sha2-nistp256"),
             C.clave_publica("RSA", 2048), C.clave_publica("RSA", 4096), C.clave_publica("P-256", 256),
             C.suite_tls("TLS_AES_256_GCM_SHA384")]
    rank = {a.clave: a.semaforo for a in RANKING}
    for semaforo, _, _, clave in casos:
        assert clave is not None and semaforo == rank[clave]


@pytest.mark.parametrize("regla, esperado", [
    (lambda: C.tls_version("TLSv1"), "rojo"), (lambda: C.tls_version("TLSv1.1"), "rojo"),
    (lambda: C.tls_version("TLSv1.2"), "ambar"), (lambda: C.tls_version("TLSv1.3"), "verde"),
    (lambda: C.grupo("X25519MLKEM768"), "verde"), (lambda: C.grupo("SecP384r1MLKEM1024"), "verde"),
    (lambda: C.grupo("DHE-2048"), "ambar"),
    (lambda: C.ssh_kex("mlkem768x25519-sha256"), "verde"), (lambda: C.ssh_kex("sntrup761x25519-sha512"), "ambar"),
    (lambda: C.ssh_kex("diffie-hellman-group14-sha1"), "rojo"),
    (lambda: C.ssh_hostkey_alg("ssh-rsa"), "rojo"), (lambda: C.ssh_hostkey_alg("ssh-ed25519"), "ambar"),
    (lambda: C.suite_tls("ECDHE-RSA-AES256-SHA"), "ambar"),          # CBC aunque no lo diga el nombre
    (lambda: C.suite_tls("AES256-SHA"), "rojo"),                     # intercambio RSA: sin secreto hacia delante
    (lambda: C.suite_tls("ECDHE-RSA-DES-CBC3-SHA"), "rojo"),
    (lambda: C.suite_tls("TLS_CHACHA20_POLY1305_SHA256"), "verde"),
    (lambda: C.cifrado("aes256-cbc"), "ambar"), (lambda: C.cifrado("chacha20-poly1305@openssh.com"), "verde"),
    (lambda: C.mac("hmac-sha1"), "ambar"), (lambda: C.mac("hmac-sha2-512-etm@openssh.com"), "verde"),
    (lambda: C.clave_publica("RSA", 1024), "rojo"), (lambda: C.clave_publica("DSA", 1024), "rojo"),
    (lambda: C.firma_certificado("sha1WithRSAEncryption"), "rojo"),
])
def test_reglas(regla, esperado):
    assert regla()[0] == esperado


def test_etiqueta_y_resumen():
    assert C.etiqueta("RSA", 2048) == "RSA-2048" and C.etiqueta("P-384", 384) == "P-384"
    hs = [C.hallazgo("x", "c", str(i), (s, "", "", None)) for i, s in enumerate(["rojo", "ambar", "verde", "verde"])]
    r = C.resumen(hs)
    assert (r["total"], r["rojo"], r["ambar"], r["verde"], r["pct_vulnerable"]) == (4, 1, 1, 2, 50.0)
    assert C.resumen([])["pct_vulnerable"] == 0.0


# ---------------------------------------------------------------------------
# SSH: KEXINIT leído a mano, contra un servidor falso
# ---------------------------------------------------------------------------
def _kexinit_falso(listas: list[str]) -> bytes:
    carga = bytes([20]) + b"\x00" * 16 + b"".join(struct.pack(">I", len(x)) + x.encode() for x in listas)
    carga += b"\x00" + b"\x00\x00\x00\x00"                          # first_kex_packet_follows + reservado
    relleno = 8 - (len(carga) + 5) % 8 + 8
    return struct.pack(">IB", len(carga) + relleno + 1, relleno) + carga + b"\x00" * relleno


def test_kexinit_parseado():
    listas = ["mlkem768x25519-sha256,curve25519-sha256,ext-info-s,kex-strict-s-v00@openssh.com", "ssh-ed25519",
              "aes256-gcm@openssh.com", "aes256-gcm@openssh.com", "hmac-sha2-256", "hmac-sha2-256", "none", "none",
              "", ""]
    srv = socket.create_server(("127.0.0.1", 0))
    puerto = srv.getsockname()[1]

    def servir():
        con, _ = srv.accept()
        with con:
            con.sendall(b"un saludo previo\r\nSSH-2.0-Falso_1.0\r\n" + _kexinit_falso(listas))
            con.recv(100)

    hilo = threading.Thread(target=servir, daemon=True)
    hilo.start()
    banner, leidas = ssh.kexinit("127.0.0.1", puerto)
    srv.close()
    assert banner == "SSH-2.0-Falso_1.0"
    assert leidas["kex"][0] == "mlkem768x25519-sha256" and leidas["claves_host"] == ["ssh-ed25519"]
    assert leidas["idiomas_c2s"] == []


def test_kexinit_rechaza_lo_que_no_es_ssh():
    srv = socket.create_server(("127.0.0.1", 0))
    puerto = srv.getsockname()[1]

    def servir():
        con, _ = srv.accept()
        with con:
            con.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")

    threading.Thread(target=servir, daemon=True).start()
    with pytest.raises(ConnectionError):
        ssh.kexinit("127.0.0.1", puerto)
    srv.close()


# ---------------------------------------------------------------------------
# Ficheros: nunca se lee el contenido de una privada
# ---------------------------------------------------------------------------
def _material(carpeta: Path) -> bytes:
    from datetime import UTC, datetime, timedelta

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519
    from cryptography.x509.oid import NameOID

    k = ec.generate_private_key(ec.SECP256R1())
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "prueba")])
    ahora = datetime.now(UTC)
    cert = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(k.public_key())
            .serial_number(1).not_valid_before(ahora).not_valid_after(ahora + timedelta(days=30))
            .sign(k, hashes.SHA256()))
    (carpeta / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    privada = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption())
    (carpeta / "clave.pem").write_bytes(privada)
    os.chmod(carpeta / "clave.pem", 0o644)
    pub = ed25519.Ed25519PrivateKey.generate().public_key().public_bytes(serialization.Encoding.OpenSSH,
                                                                          serialization.PublicFormat.OpenSSH)
    (carpeta / "id.pub").write_bytes(pub + b" yo@casa\n")
    (carpeta / "enlace.pem").symlink_to(carpeta / "clave.pem")
    return privada


def test_ficheros(tmp_path):
    privada = _material(tmp_path)
    r = ficheros.sondear((tmp_path,))
    por_cat = {(h.categoria, h.algoritmo): h for h in r["hallazgos"]}
    assert por_cat[("fichero · certificado", "P-256")].semaforo == "rojo"
    assert por_cat[("fichero · clave pública", "Ed25519")].semaforo == "ambar"
    assert por_cat[("fichero · permisos", "644")].semaforo == "rojo"
    assert por_cat[("fichero · clave privada", "PKCS#8")].semaforo == "verde"
    assert not any("enlace" in h.objetivo for h in r["hallazgos"]), "no se siguen enlaces"
    volcado = json.dumps([h.como_dict() for h in r["hallazgos"]])
    cuerpo = b"".join(privada.splitlines()[1:-1]).decode()
    assert cuerpo[:40] not in volcado and "PRIVATE KEY-----" not in volcado


# ---------------------------------------------------------------------------
# CBOM (CycloneDX 1.6)
# ---------------------------------------------------------------------------
def test_cbom_cyclonedx():
    hs = [C.hallazgo("srv", "TLS · versión", "TLSv1.3", C.tls_version("TLSv1.3")),
          C.hallazgo("srv", "TLS · grupo", "secp256r1", C.grupo("secp256r1")),
          C.hallazgo("srv", "TLS · grupo", "X25519MLKEM768", C.grupo("X25519MLKEM768")),
          C.hallazgo("srv", "TLS · certificado", "RSA-2048", C.clave_publica("RSA", 2048), sujeto="CN=a",
                     emisor="CN=a", caduca="2027-01-01"),
          C.hallazgo("f/k", "fichero · clave privada", "OpenSSH", ("verde", "", "", None))]
    b = cbom.generar(hs, "prueba")
    assert b["bomFormat"] == "CycloneDX" and b["specVersion"] == "1.6"
    assert b["serialNumber"].startswith("urn:uuid:")
    refs = [c["bom-ref"] for c in b["components"]]
    assert len(set(refs)) == len(refs) == len(hs)
    tipos = {c["name"]: c["cryptoProperties"]["assetType"] for c in b["components"]}
    assert tipos == {"TLSv1.3": "protocol", "secp256r1": "algorithm", "X25519MLKEM768": "algorithm",
                     "RSA-2048": "certificate", "OpenSSH": "related-crypto-material"}
    alg = {c["name"]: c["cryptoProperties"].get("algorithmProperties", {}) for c in b["components"]}
    assert alg["secp256r1"]["nistQuantumSecurityLevel"] == 0             # Shor
    assert alg["X25519MLKEM768"] == {"primitive": "kem", "nistQuantumSecurityLevel": 3}
    props = {p["name"]: p["value"] for p in b["components"][1]["properties"]}
    assert props["cryptoserac:semaforo"] == "rojo" and props["cryptoserac:ranking_fase1"] == "p256"


# ---------------------------------------------------------------------------
# Laboratorio y demo completa
# ---------------------------------------------------------------------------
def _cerrado(puerto: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", puerto), timeout=0.5).close()
        return False
    except OSError:
        return True


@sin_lab
def test_laboratorio_antes_y_despues():
    from cryptoserac.scanner.demo import escanear

    lista = LB.cargar()
    with L.Laboratorio(lista, "antes") as lab:
        antes = escanear(lista)
    assert _cerrado(lab.tls.puerto) and _cerrado(lab.ssh.puerto), "el laboratorio tiene que apagarse al salir"
    with L.Laboratorio(lista, "despues"):
        despues = escanear(lista)
    alg = {e: {(h.categoria, h.algoritmo): h.semaforo for h in x["hallazgos"]}
           for e, x in (("antes", antes), ("despues", despues))}
    assert alg["antes"][("TLS · versión", "TLSv1")] == "rojo"            # TLS 1.0 de verdad (Fedora lo bloquea)
    assert alg["antes"][("SSH · kex", "diffie-hellman-group14-sha1")] == "rojo"
    assert alg["antes"][("fichero · permisos", "644")] == "rojo"
    assert alg["despues"][("TLS · grupo", "X25519MLKEM768")] == "verde"
    assert alg["despues"][("SSH · kex", "mlkem768x25519-sha256")] == "verde"
    assert ("TLS · versión", "TLSv1.2") not in alg["despues"]
    assert antes["resumen"]["rojo"] > 0 and despues["resumen"]["rojo"] == 0
    assert despues["resumen"]["pct_vulnerable"] < antes["resumen"]["pct_vulnerable"]


def test_cambios_son_lineas_de_config():
    c = L.cambios()
    assert set(c) == {"sshd_config", "nginx (TLS)"}
    assert ("KexAlgorithms mlkem768x25519-sha256,mlkem1024nistp384-sha384"
            in [d for _, d in c["sshd_config"]])
    assert all(a != d for pares in c.values() for a, d in pares)


@sin_lab
def test_run_fase8(tmp_path):
    env = {**os.environ, "CRYPTOSERAC_ASSETS": str(tmp_path), "COLUMNS": "200"}
    r = subprocess.run([sys.executable, str(RAIZ / "run.py"), "--fase", "8"], capture_output=True, text=True,
                       cwd=RAIZ, timeout=300, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "no lo escaneo" in r.stdout                                     # la prueba de la valla
    d = json.loads((tmp_path / "fase8.json").read_text(encoding="utf-8"))
    assert d["mejora"]["rojos"][0] > 0 and d["mejora"]["rojos"][1] == 0
    for f in ("fase8_cbom_antes.json", "fase8_cbom_despues.json", "fase8_informe_antes.md",
              "fase8_informe_despues.md", "fase8_semaforo.png", "fase8_cambios.png", "fase8_donut.png"):
        assert (tmp_path / f).stat().st_size > 0, f
    informe = (tmp_path / "fase8_informe_antes.md").read_text(encoding="utf-8")
    assert "## 🔴 Arreglar ya" in informe and "% vulnerable" in informe
    assert json.loads((tmp_path / "fase8_cbom_despues.json").read_text())["specVersion"] == "1.6"


@sin_lab
def test_scan_cli_guarda_fuera_de_git(tmp_path, monkeypatch):
    from cryptoserac.scanner import demo

    monkeypatch.setattr(demo, "RAIZ", tmp_path)
    assert demo.escanear_cli(lab="despues") == 0
    salidas = list((tmp_path / "demo" / "tmp" / "escaneos").iterdir())
    assert {p.suffix for p in salidas} == {".json", ".md"}
    r = subprocess.run(["git", "check-ignore", "-q", "demo/tmp/escaneos/x.json"], cwd=RAIZ)
    assert r.returncode == 0, "los escaneos reales no pueden ir a git"


def test_fase8_registrada_y_documentada():
    from cryptoserac import estilo
    from cryptoserac.fases import fase

    f = fase(8)
    assert f.estado == "v2" and f.ejecutar == "cryptoserac.scanner.demo:ejecutar"
    for doc in (RAIZ / "docs" / "fase_8.md", RAIZ / "research" / "notes" / "fase_8.md"):
        assert not estilo.problemas(doc), (doc, estilo.problemas(doc))
    assert "notes/fase_8.md" in (RAIZ / "research" / "README.md").read_text(encoding="utf-8")
