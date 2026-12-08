# Fase 3 · ML-KEM completo (FIPS 203) 🔑

> ML-KEM desde cero → KeyGen, Encaps y Decaps para 512, 768 y 1024.

```mermaid
sequenceDiagram
  participant A as Alice
  participant B as Bob
  A->>A: KeyGen() → ek (pública), dk (secreta)
  A->>B: ek · 1184 B
  B->>B: Encaps(ek) → K, c
  B->>A: c · 1088 B
  A->>A: Decaps(dk, c) → K
  Note over A,B: mismo K de 32 bytes
```

![Intercambio real](../demo/assets/fase3_intercambio.png)

**Intuición:** Bob encapsula un secreto aleatorio en el ciphertext c. Solo la clave de desencapsulación dk de Alice lo recupera.

![240 vectores del NIST en verde](../demo/assets/fase3_acvp.png)

| Prueba | Resultado |
|---|---:|
| vectores NIST ACVP | 240/240 |
| kyber-py bit a bit | 60/60 |
| fuzzing (c corrupto) | 300/300 rechazos implícitos |

![Tamaños: clásico vs post-cuántico](../demo/assets/fase3_tamanos.png)

💡 **Insight:** si un atacante modifica c → no hay error, sale una clave pseudoaleatoria (transformada Fujisaki-Okamoto). La respuesta no le da información.

🎬 [clip de la fase](../demo/clips/fase_3.mp4) · 📝 [apunte](../research/notes/fase_3.md) · versión larga en la etiqueta git `v1`
