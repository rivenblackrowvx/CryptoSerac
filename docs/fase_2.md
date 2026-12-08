# Fase 2 · Matemáticas: anillos y NTT 🧮

> Las piezas de ML-KEM → números módulo 3329, polinomios de 256 coeficientes y la NTT de FIPS 203.

![Mariposas de la NTT](../demo/assets/fase2_mariposas.gif)

```
R_q = Z_q[X] / (X²⁵⁶ + 1)      q = 3329 · ζ = 17
mariposa:  (a, b) → (a + ζ·b,  a − ζ·b)
```

**Intuición:** como X²⁵⁶ = −1, un término de grado ≥ 256 se reduce a grado bajo con el signo cambiado (anillo negacíclico). Cada mariposa hace 1 multiplicación y produce 2 resultados.

![Ingenua vs NTT](../demo/assets/fase2_benchmark.png)

| n = 256 | Ingenua | NTT |
|---|---:|---:|
| multiplicaciones | 65.536 | 3.584 |
| tiempo (Python) | ×1 | ~×9 más rápida |

✅ NTT = ingenua = kyber-py → hypothesis con miles de pares + **65.536 pares de monomios** (bilinealidad = demostración).

![LWE explicado con una imagen](../demo/assets/fase2_lwe.png)

⚠️ **Ojo:** Python puro y no constant-time → la Fase 5 explota justo eso.

🎬 [clip de la fase](../demo/clips/fase_2.mp4) · 📝 [apunte](../research/notes/fase_2.md) · versión larga en la etiqueta git `v1`
