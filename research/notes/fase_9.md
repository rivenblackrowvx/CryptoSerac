# 📝 Apunte · Fase 9 · Benchmarks y dashboard

![Mosca con el Q-Day en 2035](../../demo/assets/fase9_mosca_a.png)

💭 **Reflexión:** en la v1 comparaba mi Python con RSA en C → "ML-KEM es lento". Era culpa del lenguaje, no del algoritmo.

❓ **Duda que tuve:** ¿y comparado en C? → `cryptography` ya trae el ML-KEM de OpenSSL. C contra C: ML-KEM-768 encapsula ×3 más rápido que X25519.

⚠️ **Ojo:** `cryptography` lleva su propio OpenSSL (4.0), no el del sistema (3.5). Apunto siempre cuál mido.

💡 **Insight (🟡 interpretación mía):** el freno de la migración no es la CPU → son los ~1.100 B por handshake (MTU, UDP, IoT) y la compatibilidad.

🔗 **Lo relaciono con:** Fase 1 → Mosca, ahora con deslizadores; Fase 6 → el perfil A cuesta bytes, no tiempo.

✅ **Conclusión:** interoperable 20/20 con OpenSSL, y Mosca dice: nóminas a tiempo con el Q-Day en 2035, tarde con 2030.
