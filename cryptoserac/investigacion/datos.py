"""Fase 1 · Los DATOS de mi investigación (una sola fuente de verdad).

Todo lo que sale en research/ (diagramas, ranking, timeline, fuentes y
glosario) se genera a partir de aquí. Así:
  - cada hecho apunta a fuentes que existen (lo comprueba un test);
  - el escáner de la Fase 8 reutiliza el MISMO ranking semáforo;
  - el dashboard de la Fase 9 reutiliza la timeline y la fórmula de Mosca.

Regla: separo siempre hecho ✅ / interpretación 🟡 / rumor ❌, con fuente y fecha.
Fecha de consulta de todas las fuentes: 7 de diciembre de 2026.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

CONSULTA = date(2026, 12, 7)

# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
FIABILIDAD = ("oficial", "experto", "prensa", "rumor")


@dataclass(frozen=True)
class Fuente:
    titulo: str
    org: str
    fecha: date | None
    fiabilidad: str               # oficial | experto | prensa | rumor
    url: str | None
    leida: bool                   # True: la he leído entera · False: solo vista en buscador o no accesible
    nota: str = ""


FUENTES: dict[str, Fuente] = {
    # --- oficiales ---
    "nist_stmt": Fuente("NIST statement on implications of recent research on cryptographic security", "NIST",
                        date(2026, 12, 3), "oficial",
                        "https://www.nist.gov/pqc/nist-statement-implications-recent-research-cryptographic-security",
                        True, "confía en sus estándares PQC; calendario de retirada 'más agresivo', sin fechas aún"),
    "nist_hqc": Fuente("NIST selects HQC as fifth algorithm for post-quantum encryption", "NIST", date(2025, 3, 11),
                       "oficial",
                       "https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption",
                       True, "HQC = respaldo de ML-KEM con otra matemática (códigos); estándar final previsto en 2027"),
    "nist_ir8547": Fuente("NIST IR 8547 · Transition to Post-Quantum Cryptography Standards", "NIST",
                          date(2026, 10, 27), "oficial", "https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf",
                          False, "RSA/ECC: obsoletos tras 2030, prohibidos tras 2035 (versión final, oct. 2026)"),
    "ncsc_urgent": Fuente("NCSC advises urgent action on migration to post-quantum cryptography", "NCSC (Reino Unido)",
                          date(2026, 12, 2), "oficial",
                          "https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography",
                          True, "acciones prioritarias antes del 1/1/2031"),
    "ncsc_stmt": Fuente("NCSC statement on recent post-quantum cryptography research", "NCSC (Reino Unido)",
                        date(2026, 12, 1), "oficial",
                        "https://www.ncsc.gov.uk/sites/default/files/2026-12/NCSC-statement-on-recent-post-quantum-cryptography-research.pdf",
                        False, "el trabajo de Anthropic no amenaza ML-KEM ni ML-DSA"),
    "joint_stmt": Fuente("Joint statement on transition to post-quantum cryptography", "Amazon, Anthropic, Apple, "
                         "Cloudflare, Google, Meta, Microsoft, OpenAI y Oracle", date(2026, 12, 2), "oficial",
                         "https://openai.com/index/joint-statement-post-quantum-cryptography/", True,
                         "migrar 'as soon as possible'; no nombra algoritmos ni fechas"),
    "anthropic_jul": Fuente("Discovering cryptographic weaknesses (HAWK y AES reducido)",
                            "Anthropic · Frontier Red Team",
                            date(2026, 7, 28), "oficial",
                            "https://www.anthropic.com/research/discovering-cryptographic-weaknesses", True,
                            "antecedente: sin impacto práctico en sistemas actuales"),
    "anthropic_x": Fuente("Anuncio de los 4 papers sobre criptografía de retículos", "Anthropic (X)",
                          date(2026, 11, 30), "oficial", "https://x.com/AnthropicAI/status/2127538548119339339", False),
    # --- expertos ---
    "cirg": Fuente("Initial Assessment of Anthropic's Findings on Lattice Cryptography",
                   "Cryptography Incident Review Group (21 criptógrafos)", date(2026, 11, 30), "experto",
                   "https://cirg.org/statements/1/", True,
                   "ataque cuántico 'galáctico'; recomienda seguir migrando e híbridos de matemáticas distintas"),
    "valsorda": Fuente("What to Make of the NSA Advisory", "Filippo Valsorda", date(2026, 12, 2), "experto",
                       "https://words.filippo.io/nsa-advisory/", True,
                       "SU lectura: curvas de 256 bits 'likely broken or significantly weaker'"),
    "trailofbits": Fuente("Answering your questions about Anthropic's lattice cryptography results", "Trail of Bits",
                          date(2026, 12, 1), "experto",
                          "https://blog.trailofbits.com/2026/12/01/answering-your-questions-about-anthropics-lattice-cryptography-results/",
                          True, "'no immediate action' para ML-KEM, ML-DSA o FN-DSA"),
    "bitsight": Fuente("No Fire Yet, but Plenty of Smoke Around NIST's P-256 Elliptic Curve", "Bitsight",
                       date(2026, 12, 4), "experto", "https://www.bitsight.com/blog/is-nist-p-256-elliptic-curve-broken",
                       True, "nadie ha demostrado una rotura de P-256"),
    "kaspersky": Fuente("AI cryptanalysis and P-256", "Kaspersky (Stan Kaminsky)", date(2026, 12, 7), "experto",
                        "https://www.kaspersky.com/blog/ai-cryptanalysis-p256-2026/58863/", True,
                        "lista 'weaker' de Mozilla: P-256, Curve25519 y RSA-2048; "
                        "Cloudflare adelanta a finales de 2027"),
    "postquantum": Fuente("Anthropic Lattice Attack: What It Means for ML-KEM", "PostQuantum.com (Marin Ivezic)",
                          date(2026, 12, 1), "experto",
                          "https://postquantum.com/post-quantum/anthropic-lattice-attack-ml-kem/", True,
                          "ML-KEM-768 como mínimo para lo nuevo"),
    # --- prensa ---
    "register_joyce": Fuente("Calm the FUD down and use post-quantum cryptography, says former NSA cyber boss",
                             "The Register", date(2026, 12, 4), "prensa",
                             "https://www.theregister.com/security/2026/12/04/calm-the-fud-down-and-use-post-quantum-cryptography-says-former-nsa-cyber-boss/5314463",
                             True, "Rob Joyce (LinkedIn, 3/12): 'There is no break of RSA'"),
    "bleeping_chrome": Fuente("Google Chrome to block ECDSA P-256 CA certs amid cryptography warnings",
                              "BleepingComputer", date(2026, 12, 4), "prensa",
                              "https://www.bleepingcomputer.com/news/security/google-chrome-to-block-ecdsa-p-256-ca-certs-amid-cryptography-warnings/",
                              True, "Chrome: CAs con clave P-256 sin confianza desde el 15/03/2027"),
    "tqi": Fuente("Leading tech companies back faster shift to post-quantum cryptography", "The Quantum Insider",
                  date(2026, 12, 3), "prensa",
                  "https://thequantuminsider.com/2026/12/03/leading-tech-companies-back-faster-shift-to-post-quantum-cryptography/",
                  True),
    "precursor": Fuente("AI cryptography discoveries: post-quantum live updates", "Precursor Security",
                        date(2026, 12, 3), "prensa",
                        "https://www.precursorsecurity.com/blog/ai-cryptography-discoveries-post-quantum-live-updates",
                        True, "directo actualizado hasta el 7/12"),
    "cvetools": Fuente("Was RSA broken? What is confirmed (December 2026)", "CVE Tools", date(2026, 12, 4), "prensa",
                       "https://cve.tools/blog/was-rsa-broken-what-is-confirmed-december-2026", True,
                       "'RSA-2048 has not been broken'"),
    "medianama": Fuente("CERT-In calls for post-quantum cryptography: why it matters", "MediaNama",
                        date(2026, 12, 7), "prensa",
                        "https://www.medianama.com/2026/12/223-cert-in-advisory-post-quantum-encryption/", True,
                        "aviso crítico CERT-In del 4/12 (CIAD-2026-0063), riesgo HNDL"),
    "biometric": Fuente("NIST plans faster phaseout of quantum-vulnerable cryptography", "Biometric Update",
                        date(2026, 12, 5), "prensa",
                        "https://www.biometricupdate.com/202612/nist-plans-faster-phaseout-of-quantum-vulnerable-cryptography",
                        True, "orden ejecutiva de EE. UU. (jun. 2026): 31/12/2030 y 31/12/2031"),
    "bleeping_oa": Fuente("Anthropic, OpenAI confirm flaws in cryptography securing the internet", "BleepingComputer",
                          date(2026, 12, 5), "prensa",
                          "https://www.bleepingcomputer.com/news/security/anthropic-openai-confirm-flaws-in-cryptography-securing-the-internet/",
                          False),
    "thn_nsa": Fuente("NSA urges immediate post-quantum migration", "The Hacker News", date(2026, 12, 2), "prensa",
                      "https://thehackernews.com/2026/12/nsa-urges-immediate-post-quantum.html", False,
                      "no accesible el 7/12 (HTTP 403)"),
    "npr": Fuente("Anthropic AI and lattice-based encryption", "NPR", date(2026, 11, 30), "prensa",
                  "https://www.npr.org/2026/11/30/nx-s1-6058206/anthropic-ai-lattice-advanced-encryption", False,
                  "no accesible el 7/12 (sin respuesta)"),
    "aaronson_cov": Fuente("AI labs hold unpublished crypto 'bombshells', a top theorist says", "AI Weekly",
                           date(2026, 11, 25), "prensa",
                           "https://aiweekly.co/issues/"
                           "ai-labs-hold-unpublished-crypto-bombshells-a-top-theorist", False,
                           "cita el blog de Scott Aaronson (Shtetl-Optimized)"),
    # --- rumor ---
    "x_rumor": Fuente("Hilos en X: 'un laboratorio de IA ha roto RSA-2048'", "redes sociales", date(2026, 11, 25),
                      "rumor", None, False, "sin ninguna evidencia; desmentido por fuentes primarias"),
}


# ---------------------------------------------------------------------------
# Timeline de diciembre de 2026
# ---------------------------------------------------------------------------
ESTADOS = {"hecho": "✅", "interpretacion": "🟡", "rumor": "❌"}


@dataclass(frozen=True)
class Evento:
    fecha: date
    corto: str                    # cabe en la timeline (una línea)
    estado: str                   # hecho | interpretacion | rumor
    fuentes: tuple[str, ...]
    detalle: str = ""


EVENTOS: tuple[Evento, ...] = (
    Evento(date(2026, 11, 25), "Aaronson: 'virtualmente seguro' de hallazgos sin publicar", "interpretacion",
           ("aaronson_cov",), "él mismo dice no saber qué son; puede ser un 'teléfono roto'"),
    Evento(date(2026, 11, 25), "Rumor: 'la IA ha roto RSA-2048'", "rumor", ("x_rumor", "cvetools"),
           "nadie lo ha demostrado; las fuentes primarias lo niegan"),
    Evento(date(2026, 11, 30), "Anthropic: 4 papers, ataque CUÁNTICO a retículos", "hecho",
           ("cirg", "trailofbits", "anthropic_x"), "algoritmo cuasi-polinómico contra ciertos problemas de módulo"),
    Evento(date(2026, 11, 30), "CIRG (21 criptógrafos): ataque 'galáctico'", "hecho", ("cirg", "postquantum"),
           "más caro que los ataques ya conocidos a los tamaños reales"),
    Evento(date(2026, 12, 1), "NCSC y Trail of Bits: ML-KEM y ML-DSA siguen bien", "hecho",
           ("ncsc_stmt", "trailofbits")),
    Evento(date(2026, 12, 2), "NSA: acelerar 'inmediatamente' la migración PQC", "hecho",
           ("valsorda", "precursor", "thn_nsa"),
           "inventariar curvas distintas de P-384/P-521, EdDSA y pairings; RSA no está en la lista"),
    Evento(date(2026, 12, 2), "NSA + CISA + ONCD: 'no immediate and widespread threat'", "hecho", ("precursor",)),
    Evento(date(2026, 12, 2), "9 empresas: migrar 'as soon as possible'", "hecho", ("joint_stmt", "tqi")),
    Evento(date(2026, 12, 2), "NCSC: acciones prioritarias antes de 2031", "hecho", ("ncsc_urgent",)),
    Evento(date(2026, 12, 2), "Valsorda: curvas de 256 bits 'probablemente rotas'", "interpretacion", ("valsorda",),
           "deduce de la lista de la NSA; no es un anuncio oficial"),
    Evento(date(2026, 12, 3), "Chrome: fuera CAs P-256 el 15/03/2027", "hecho", ("bleeping_chrome", "bitsight")),
    Evento(date(2026, 12, 3), "NIST: confía en PQC y endurecerá la retirada", "hecho", ("nist_stmt", "biometric"),
           "anuncia un calendario más agresivo, todavía sin fechas"),
    Evento(date(2026, 12, 3), "Schneier: 'me dicen que P-256 está roto'", "rumor", ("bitsight", "bleeping_chrome"),
           "de oídas, sin detalles técnicos; nadie lo ha demostrado"),
    Evento(date(2026, 12, 3), "Rob Joyce: 'There is no break of RSA'", "hecho", ("register_joyce",),
           "también: 'Elliptic curve crypt is still solid'"),
    Evento(date(2026, 12, 4), "CERT-In: alerta crítica + riesgo HNDL", "hecho", ("medianama",)),
    Evento(date(2026, 12, 5), "OpenAI y Anthropic confirman debilidades sin nombrarlas", "hecho",
           ("bleeping_oa", "kaspersky"), "'siempre han existido' en la matemática; no relacionadas con los papers"),
    Evento(date(2026, 12, 7), "Mozilla (vía Kaspersky): P-256, Curve25519 y RSA-2048 'más débiles'", "hecho",
           ("kaspersky",), "y Cloudflare adelanta su migración completa a finales de 2027"),
)


# ---------------------------------------------------------------------------
# Ranking semáforo (lo reutiliza el escáner de la Fase 8)
# ---------------------------------------------------------------------------
SEMAFORO = {"verde": "🟢", "ambar": "🟡", "rojo": "🔴"}


@dataclass(frozen=True)
class Algoritmo:
    clave: str                    # identificador estable (lo usa el escáner de la Fase 8)
    nombre: str
    tipo: str                     # simétrico | hash | KEM | firma | intercambio | RSA
    bits_clasico: int             # seguridad clásica aproximada (bits)
    bits_cuantico: int            # misma métrica frente a un ordenador cuántico (0 = lo rompe Shor)
    ataque_cuantico: str          # Shor | Grover | ninguno conocido práctico
    semaforo: str                 # verde | ambar | rojo
    estado: str                   # estado a diciembre de 2026 (corto)
    recomendacion: str
    fuentes: tuple[str, ...] = field(default_factory=tuple)


# Métrica: "bits" = log2 del coste del mejor ataque conocido. Para la PQC uso su categoría NIST
# (equivalente a romper AES-128/192/256) y le aplico Grover igual que a AES: así todo es comparable.
# Ojo: Grover en la práctica rinde mucho menos (no se paraleliza bien) → las cifras cuánticas son pesimistas.
RANKING: tuple[Algoritmo, ...] = (
    Algoritmo("aes128", "AES-128", "simétrico", 128, 64, "Grover", "ambar", "sin cambios",
              "vale hoy; AES-256 para datos de vida larga"),
    Algoritmo("aes256", "AES-256", "simétrico", 256, 128, "Grover", "verde", "sin cambios", "usar por defecto"),
    Algoritmo("sha256", "SHA-256 / SHA-3", "hash", 256, 128, "Grover", "verde", "sin cambios", "sin cambios"),
    Algoritmo("rsa2048", "RSA-2048", "RSA", 112, 0, "Shor", "ambar", "sin rotura pública ✅",
              "migrar: NIST lo retira tras 2030", ("register_joyce", "cvetools", "nist_ir8547")),
    Algoritmo("rsa3072", "RSA-3072", "RSA", 128, 0, "Shor", "ambar", "puente aceptado por la NSA",
              "solo como puente hasta PQC", ("valsorda",)),
    Algoritmo("p256", "P-256 (ECDSA/ECDH)", "intercambio", 128, 0, "Shor", "rojo", "bajo sospecha 🟡",
              "sustituir por P-384 o híbrido; Chrome 15/03/2027", ("valsorda", "bleeping_chrome", "kaspersky")),
    Algoritmo("x25519", "X25519", "intercambio", 128, 0, "Shor", "ambar", "bajo sospecha 🟡",
              "solo dentro de X25519MLKEM768", ("valsorda", "kaspersky")),
    Algoritmo("p384", "P-384", "intercambio", 192, 0, "Shor", "ambar", "puente recomendado",
              "puente clásico (NSA, CERT-In)", ("valsorda", "medianama")),
    Algoritmo("mlkem768", "ML-KEM-768", "KEM", 192, 96, "ninguno práctico", "verde", "ataque 'galáctico'",
              "estándar de facto, en híbrido", ("cirg", "nist_stmt")),
    Algoritmo("mlkem1024", "ML-KEM-1024", "KEM", 256, 128, "ninguno práctico", "verde", "ataque 'galáctico'",
              "máximo nivel (CNSA 2.0)", ("cirg", "nist_stmt")),
    Algoritmo("mldsa65", "ML-DSA-65", "firma", 192, 96, "ninguno práctico", "verde", "ataque 'galáctico'",
              "firmas nuevas (en híbrido)", ("cirg", "nist_stmt")),
    Algoritmo("slhdsa", "SLH-DSA-192s", "firma", 192, 96, "ninguno práctico", "verde", "sin cambios (solo hash)",
              "el más conservador; firmas grandes", ("biometric",)),
    Algoritmo("hqc", "HQC-192", "KEM", 192, 96, "ninguno práctico", "verde", "estándar en camino",
              "respaldo de ML-KEM (otra matemática)", ("nist_hqc", "cirg")),
)


def algoritmo(clave: str) -> Algoritmo:
    return next(a for a in RANKING if a.clave == clave)


# ---------------------------------------------------------------------------
# Qué está afectado y qué no (dic 2026)
# ---------------------------------------------------------------------------
AFECTADO: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    # (grupo, algoritmos, explicación corta, fuentes)
    ("Sin rotura pública", "RSA-2048 / 3072", "nadie ha roto RSA (pero Shor sí lo hará)",
     ("register_joyce", "cvetools")),
    ("Bajo sospecha", "P-256 · X25519 · Ed25519", "lista de la NSA + lectura de Valsorda", ("valsorda", "bitsight")),
    ("Teórico / galáctico", "ML-KEM · ML-DSA", "ataque cuántico sin impacto práctico", ("cirg", "nist_stmt")),
    ("Sin cambios", "AES-256 · SHA-2/3 · SLH-DSA · HQC", "nada nuevo contra ellos", ("trailofbits",)),
)


# ---------------------------------------------------------------------------
# Mapa de la criptografía (mindmap) y "problemas difíciles"
# ---------------------------------------------------------------------------
# Cada hoja: (texto, nivel) con nivel = ok | aviso | roto | info (color en el diagrama).
MAPA: dict[str, list[tuple[str, str]]] = {
    "Clásica histórica": [("César", "roto"), ("Vigenère", "roto"), ("Enigma", "roto")],
    "Simétrica": [("AES (bloque)", "ok"), ("ChaCha20 (flujo)", "ok"), ("modo ECB", "roto"), ("modo CBC", "aviso"),
                  ("modo GCM", "ok")],
    "Asimétrica": [("RSA", "aviso"), ("Diffie-Hellman", "aviso"), ("P-256", "aviso"), ("P-384", "aviso"),
                   ("X25519", "aviso"), ("Ed25519", "aviso"), ("secp256k1", "aviso")],
    "Hash": [("SHA-2", "ok"), ("SHA-3", "ok"), ("BLAKE3", "ok")],
    "MAC / AEAD": [("HMAC", "ok"), ("AES-GCM", "ok"), ("ChaCha20-Poly1305", "ok")],
    "Post-cuántica": [("ML-KEM · retículos", "ok"), ("ML-DSA · retículos", "ok"), ("FN-DSA · retículos", "ok"),
                      ("SLH-DSA · hash", "ok"), ("HQC · códigos", "ok"), ("McEliece · códigos", "ok"),
                      ("SIKE · isogenias (2022)", "roto")],
    "Cuántica": [("QKD (no es PQC)", "info")],
}


@dataclass(frozen=True)
class Familia:
    clave: str
    nombre: str
    problema: str                 # el "problema difícil"
    cristiano: str                # explicado en una línea
    ejemplos: str
    cuantico: str                 # qué le hace un ordenador cuántico


FAMILIAS: tuple[Familia, ...] = (
    Familia("factorizacion", "RSA", "Factorizar N = p · q", "multiplicar es fácil; deshacerlo, no",
            "RSA-2048, RSA-3072", "Shor lo rompe"),
    Familia("logdiscreto", "Curvas elípticas", "Logaritmo discreto: Q = k · P",
            "saltar k veces es fácil; adivinar k, no",
            "P-256, P-384, X25519, Ed25519", "Shor lo rompe"),
    Familia("lwe", "Retículos", "LWE: b = A·s + e", "con ruido, encontrar el punto de la retícula es difícil",
            "ML-KEM, ML-DSA, FN-DSA", "sin ataque práctico"),
    Familia("codigos", "Códigos", "Decodificar con errores", "corregir errores sin la estructura secreta",
            "HQC, Classic McEliece", "sin ataque práctico"),
    Familia("hash", "Hash", "Invertir un hash", "ir hacia atrás es adivinar a ciegas",
            "SHA-2, SHA-3, SLH-DSA", "Grover: solo la mitad de bits"),
    Familia("isogenias", "Isogenias", "Caminos entre curvas", "SIKE cayó en 2022 con un PC normal",
            "SIKE (roto), CSIDH", "SIKE roto en clásico"),
)


# ---------------------------------------------------------------------------
# Teorema de Mosca: X + Y > Z → ya voy tarde
# ---------------------------------------------------------------------------
def mosca(x: float, y: float, z: float) -> tuple[float, bool]:
    """X = años que el dato tiene que seguir secreto · Y = años que tardo en migrar · Z = años hasta el Q-Day.

    Devuelve (margen, voy_tarde). Margen negativo = los años en los que mis datos ya estarán expuestos.
    """
    if min(x, y, z) < 0:
        raise ValueError("X, Y y Z son años: no pueden ser negativos")
    margen = z - (x + y)
    return margen, margen < 0


# Ejemplos para la gráfica (X, Y). Z no lo sabe nadie: la gráfica enseña una banda de escenarios.
EJEMPLOS_MOSCA: tuple[tuple[str, float, float], ...] = (
    ("Sesión web", 0.1, 2),
    ("Nóminas", 5, 3),
    ("Historial médico", 25, 5),
    ("Secretos de Estado", 50, 7),
)
# Escenarios de Q-Day contados desde 2026 (el GAO habla de "tan pronto como en los 2030").
Z_ESCENARIOS = (4, 9, 14)  # 2030 · 2035 · 2040


# ---------------------------------------------------------------------------
# Roadmap: ahora vs Q-Day + checklist blue team
# ---------------------------------------------------------------------------
AHORA = (
    "Inventario criptográfico (CBOM)",
    "Híbridos en TLS, VPN y SSH",
    "P-384 en vez de P-256 si no hay híbrido",
    "AES-256 para datos de vida larga",
    "Crypto-agility: cambiar = 1 línea",
    "Preguntar a proveedores su plan PQC",
    "Priorizar datos de vida larga (HNDL)",
)
QDAY = (
    "Solo PQC (fuera RSA y ECC)",
    "Revocar la PKI clásica",
    "Rotar todas las claves",
    "Monitorizar algoritmos y versiones",
    "HQC listo como respaldo de ML-KEM",
)
CHECKLIST = (
    ("Inventario", "Listo los certificados (algoritmo, tamaño, caducidad, CA)"),
    ("Inventario", "Listo los kex de TLS y SSH de cada servicio"),
    ("Inventario", "Marco los datos que deben seguir secretos 10+ años"),
    ("TLS", "TLS 1.3 activo; TLS 1.0/1.1 fuera"),
    ("TLS", "Ofrezco X25519MLKEM768 (híbrido)"),
    ("TLS", "Ninguna CA de mi cadena usa P-256 (Chrome, 15/03/2027)"),
    ("SSH", "OpenSSH con mlkem768x25519-sha256 / sntrup761x25519"),
    ("SSH", "Claves de host ed25519/ECDSA: plan para PQC"),
    ("VPN", "IKEv2 / WireGuard: pregunto al proveedor por PQC"),
    ("Datos", "AES-256-GCM para lo que se guarda años"),
    ("Agilidad", "El algoritmo sale de la configuración, no del código"),
    ("Proveedores", "Pido por escrito su calendario PQC"),
    ("Vigilancia", "Sigo a NIST, NSA, NCSC, CERT-In y CCN-CERT"),
    ("Vigilancia", "Verifico fuentes primarias antes de reaccionar"),
)
GANTT_INICIO = date(2027, 1, 1)


# ---------------------------------------------------------------------------
# Glosario (una línea por término)
# ---------------------------------------------------------------------------
GLOSARIO: dict[str, str] = {
    "AEAD": "cifrado que además autentica (si alguien toca el mensaje, se detecta). Ej.: AES-GCM.",
    "AES": "cifrado simétrico por bloques, el estándar mundial; con 256 bits aguanta a Grover.",
    "Ataque galáctico": "ataque que gana a los demás solo con tamaños tan grandes que nunca se usarán.",
    "CA": "autoridad de certificación: firma los certificados en los que confía el navegador.",
    "CBOM": "Cryptographic Bill of Materials: inventario de toda la criptografía de un sistema.",
    "CIRG": "Cryptography Incident Review Group: 21 criptógrafos que evaluaron los papers de Anthropic.",
    "CNSA 2.0": "suite de algoritmos de la NSA para sistemas de seguridad nacional (ML-KEM-1024, ML-DSA-87…).",
    "Crypto-agility": "poder cambiar de algoritmo sin reescribir el sistema (idealmente, una línea de config).",
    "CRQC": "ordenador cuántico criptográficamente relevante: el que de verdad rompería RSA/ECC.",
    "Diffie-Hellman": "forma de acordar una clave secreta por un canal público.",
    "ECC": "criptografía de curvas elípticas: claves pequeñas; Shor la rompe.",
    "ECDSA / EdDSA": "firmas con curvas elípticas (P-256, Ed25519…).",
    "FIPS 203 / 204 / 205": "estándares del NIST de 2024: ML-KEM, ML-DSA y SLH-DSA.",
    "FN-DSA": "firma basada en Falcon (retículos); será el FIPS 206, aún sin publicar.",
    "Grover": "algoritmo cuántico de búsqueda: reduce a la mitad los bits de la simétrica.",
    "HKDF": "función que deriva claves a partir de secretos compartidos.",
    "HNDL": "Harvest Now, Decrypt Later: grabar hoy tráfico cifrado para descifrarlo el Q-Day.",
    "HQC": "KEM basado en códigos correctores; respaldo de ML-KEM con otra matemática.",
    "Híbrido": "combinar un algoritmo clásico y uno PQC: hay que romper los dos.",
    "Isogenias": "familia PQC basada en caminos entre curvas; SIKE cayó en 2022.",
    "KEM": "mecanismo para encapsular una clave: sustituye al intercambio Diffie-Hellman.",
    "LWE": "Learning With Errors: resolver ecuaciones lineales con un poco de ruido; base de ML-KEM.",
    "ML-DSA": "firma digital post-cuántica basada en retículos (FIPS 204).",
    "ML-KEM": "KEM post-cuántico basado en retículos (FIPS 203); antes se llamaba Kyber.",
    "Mosca (teorema)": "si X (vida del dato) + Y (migración) > Z (Q-Day), ya voy tarde.",
    "NTT": "transformada que multiplica polinomios rápido; el motor de ML-KEM.",
    "P-256 / P-384": "curvas elípticas del NIST de 256 y 384 bits.",
    "PKI": "toda la infraestructura de certificados, CAs y revocación.",
    "PQC": "criptografía post-cuántica: algoritmos clásicos que aguantan a un ordenador cuántico.",
    "QKD": "distribución cuántica de claves: física, no software; NO es lo mismo que PQC.",
    "Q-Day": "el día en que exista un ordenador cuántico capaz de romper RSA y ECC.",
    "Retículo": "rejilla de puntos generada por vectores base; su problema difícil sostiene ML-KEM.",
    "RSA": "cifrado y firma basados en factorizar; Shor lo rompe.",
    "Shor": "algoritmo cuántico que factoriza y resuelve logaritmos discretos: rompe RSA y ECC.",
    "SLH-DSA": "firma post-cuántica basada solo en hashes (FIPS 205); muy conservadora.",
    "TLS 1.3": "protocolo que cifra la web; donde se negocia X25519MLKEM768.",
    "X25519": "intercambio de claves con la curva Curve25519; muy usado en TLS y SSH.",
    "X25519MLKEM768": "intercambio híbrido X25519 + ML-KEM-768: el estándar de facto en TLS.",
}
