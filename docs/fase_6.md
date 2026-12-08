# Fase 6 · Protocolo híbrido con crypto-agility + HNDL

> Grabo hoy, descifro mañana → ¿qué sesiones aguantan? Y si cae una pieza, ¿cuánto cuesta cambiarla?

```mermaid
sequenceDiagram
    participant C as Cliente
    participant E as Espía (graba)
    participant S as Servidor
    Note over C: perfil = línea "activo" del TOML
    C->>E: ClientHello: perfil, pk_clásica, pk_PQC
    E->>S: (copia guardada)
    S->>C: ServerHello: ct_clásico, ct_PQC, firma ECDSA P-384 + ML-DSA-65
    Note over C,S: clave = HKDF(ss_clásico ‖ ss_PQC, transcript)
    C->>S: chat con AES-256-GCM
```

![Matriz HNDL](../demo/assets/fase6_hndl.png)

![El cambio de una línea](../demo/assets/fase6_una_linea.png)

![Coste en bytes](../demo/assets/fase6_perfiles.png)

- 🔓 Q-Day → cae lo clásico. A y B aguantan: les falta ML-KEM.
- 🔒 Supuesto "cae ML-KEM" → `activo = "A"` → `"C"` (HQC, códigos) y seguimos. Cero líneas de protocolo.
- 🛡️ La firma exige las dos mitades → downgrade, impostor y "media firma" tras el Q-Day: rechazados.

⚠️ **Ojo:** las roturas son **simuladas** (oráculo). HQC se ejecuta con liboqs 0.16, compilada en local.

🎬 [clip de la fase](../demo/clips/fase_6.mp4) · 📝 [apunte](../research/notes/fase_6.md) · versión larga en la etiqueta git `v1`
