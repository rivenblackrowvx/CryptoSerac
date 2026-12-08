# 🚦 02 · ¿Cuál es más seguro?

![Ranking semáforo](diagrams/ranking.png)

![Bits de seguridad antes y después del cuántico](diagrams/bits_seguridad.png)

**Resumen:**

- Shor → RSA y ECC bajan a **~0 bits**, da igual el tamaño.
- Grover → la simétrica se queda en **la mitad** → AES-256 sigue en 128.
- PQC → sin atajo cuántico práctico conocido.

| Si tengo… | Hago… |
|---|---|
| AES-128 | AES-256 para datos de vida larga |
| P-256 | P-384 como puente o híbrido |
| RSA-2048 | plan de migración (NIST: obsoleto tras 2030) |
| X25519 sola | X25519MLKEM768 |

💭 **Reflexión:** "más bits" ≠ "más seguro" si la matemática cae → P-384 tiene 192 bits y Shor la deja en 0.

⚠️ **Ojo:** foto a 7/12/2026. El escáner de la Fase 8 usa **estos mismos datos** (`cryptoserac/investigacion/datos.py`).
