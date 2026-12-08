# 🗺️ 01 · Mapa de la criptografía

> Antes de decidir qué es "seguro", quiero ver el bosque entero.

```mermaid
mindmap
  root((Criptografía))
    Clásica histórica
      César 💀
      Vigenère 💀
      Enigma 💀
    Simétrica
      Bloque: AES
      Flujo: ChaCha20
      Modos
        ECB ❌
        CBC
        GCM ✅
    Asimétrica
      RSA
      Diffie-Hellman
      ECC
        P-256
        P-384
        X25519
        Ed25519
        secp256k1
    Hash
      SHA-2
      SHA-3
      BLAKE3
    MAC y AEAD
      HMAC
      AES-GCM
      ChaCha20-Poly1305
    Post-cuántica
      Retículos: ML-KEM, ML-DSA, FN-DSA
      Hash: SLH-DSA
      Códigos: HQC, Classic McEliece
      Isogenias: SIKE 💀 2022
    Cuántica
      QKD ≠ PQC
```

![Mapa con semáforo](diagrams/mapa.png)

## 🧩 El "problema difícil" de cada familia

| | | |
|---|---|---|
| <img src="diagrams/familia_factorizacion.png" width="300"> | <img src="diagrams/familia_logdiscreto.png" width="300"> | <img src="diagrams/familia_lwe.png" width="300"> |
| <img src="diagrams/familia_codigos.png" width="300"> | <img src="diagrams/familia_hash.png" width="300"> | <img src="diagrams/familia_isogenias.png" width="300"> |

💡 **Insight:** la PQC no es "RSA con más bits" → es **otra matemática**. Por eso Shor no le sirve.

⚠️ **Ojo:** ChaCha20 es de **flujo**, no de bloque. Y QKD (física) ≠ PQC (software).
