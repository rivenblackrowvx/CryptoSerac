"""CBOM: Cryptography Bill of Materials en formato CycloneDX 1.6 (el estándar que usan IBM, la NSA y la CISA).

Intuición: un SBOM dice "qué librerías llevo"; un CBOM dice "qué criptografía uso y dónde". Es el primer
paso de cualquier migración PQC: no puedes cambiar lo que no sabes que tienes.

Cada algoritmo, certificado, clave o protocolo encontrado es un componente `cryptographic-asset`. El color del
semáforo y la recomendación van en `properties` con el prefijo `cryptoserac:` (CycloneDX permite extensiones así).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime

from cryptoserac.scanner.clasificar import Hallazgo, resumen

ESPEC = "1.6"


def _tipo_activo(h: Hallazgo) -> str:
    c = h.categoria
    if "certificado" in c and "firma" not in c:
        return "certificate"
    if "versión" in c:
        return "protocol"
    if "clave" in c or "permisos" in c:
        return "related-crypto-material"
    return "algorithm"


def _primitiva(h: Hallazgo) -> str:
    c = h.categoria
    if "kex" in c or "grupo" in c:
        return "kem" if "mlkem" in h.algoritmo.lower() else "key-agree"
    if "firma" in c:
        return "signature"
    if "MAC" in c:
        return "mac"
    if "suite" in c or "cifrado" in c:
        return "ae" if any(x in h.algoritmo.upper() for x in ("GCM", "CHACHA", "POLY")) else "block-cipher"
    return "other"


def _nivel_cuantico(h: Hallazgo) -> int:
    """nistQuantumSecurityLevel de CycloneDX: 0 = Shor lo rompe; 1/3/5 = equivalente a AES-128/192/256."""
    from cryptoserac.scanner.clasificar import RANK

    a = RANK.get(h.ranking or "")
    if a is None or a.bits_cuantico == 0:
        return 0
    return {64: 1, 96: 3, 128: 5}.get(a.bits_cuantico, 1)


def componente(h: Hallazgo, i: int) -> dict:
    tipo = _tipo_activo(h)
    cp: dict = {"assetType": tipo}
    if tipo == "algorithm":
        cp["algorithmProperties"] = {"primitive": _primitiva(h), "nistQuantumSecurityLevel": _nivel_cuantico(h)}
    elif tipo == "protocol":
        cp["protocolProperties"] = {"type": "tls", "version": h.algoritmo.removeprefix("TLSv")}
    elif tipo == "certificate":
        d = h.detalle
        cp["certificateProperties"] = {"subjectName": d.get("sujeto", ""), "issuerName": d.get("emisor", ""),
                                       "notValidAfter": d.get("caduca", ""), "certificateFormat": "X.509"}
    else:
        cp["relatedCryptoMaterialProperties"] = {"type": "private-key" if "privada" in h.categoria
                                                 or "permisos" in h.categoria else "public-key"}
    huella = hashlib.sha256(f"{h.objetivo}|{h.categoria}|{h.algoritmo}".encode()).hexdigest()[:12]
    props = [("semaforo", h.semaforo), ("motivo", h.motivo), ("recomendacion", h.recomendacion),
             ("objetivo", h.objetivo), ("categoria", h.categoria)]
    if h.ranking:
        props.append(("ranking_fase1", h.ranking))
    return {"type": "cryptographic-asset", "bom-ref": f"crypto-{i:03d}-{huella}", "name": h.algoritmo,
            "cryptoProperties": cp,
            "properties": [{"name": f"cryptoserac:{k}", "value": str(v)} for k, v in props]}


def generar(hallazgos: list[Hallazgo], titulo: str, ahora: datetime | None = None) -> dict:
    ahora = ahora or datetime.now(UTC)
    r = resumen(hallazgos)
    return {
        "bomFormat": "CycloneDX", "specVersion": ESPEC, "version": 1,
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {"timestamp": ahora.isoformat(timespec="seconds"),
                     "tools": {"components": [{"type": "application", "name": "CryptoSerac · escáner CBOM",
                                               "version": "2"}]},
                     "component": {"type": "application", "name": titulo, "bom-ref": "objetivo"},
                     "properties": [{"name": f"cryptoserac:{k}", "value": str(v)} for k, v in r.items()]},
        "components": [componente(h, i) for i, h in enumerate(hallazgos)],
    }
