# Fase 9 · Benchmarks y dashboard

> ¿Cuánto cuesta migrar? Medido, no supuesto. Y todo junto en una página estática.

![Benchmarks en el dashboard](../demo/assets/fase9_benchmarks.png)

- ⚖️ Comparación justa → Python contra Python (kyber-py) y **C contra C** (ML-KEM de OpenSSL).
- 🤝 Antes de medir → mi ML-KEM y el de OpenSSL se entienden en los dos sentidos.
- 💡 En C, ML-KEM-768 encapsula **más rápido** que X25519 y P-384. El coste → bytes: ×35.
- 🌐 [`web/index.html`](../web/index.html) → todas las fases, timeline de diciembre y **Mosca interactivo**:

![Mosca: nóminas con el Q-Day en 2030](../demo/assets/fase9_mosca_b.png)

⚠️ **Ojo:** medido con governor `powersave` y turbo activo (sin tocar la CPU). Las proporciones valen; los µs exactos, no.

🎬 [clip de la fase](../demo/clips/fase_9.mp4) · 📝 [apunte](../research/notes/fase_9.md) · versión larga en la etiqueta git `v1`
