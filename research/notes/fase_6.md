# 📝 Apunte · Fase 6 · Híbrido + crypto-agility

![Una línea](../../demo/assets/fase6_una_linea.png)

💭 **Reflexión:** "híbrido" protege si cae UNA pieza. Si caen las dos (curvas + ML-KEM), A y B 🔓 → el híbrido no es eterno.

❓ **Duda que tuve:** ¿cambiar de algoritmo es reescribir el protocolo? → No. Lo saqué a un TOML: cambio una línea, cero de protocolo.

💡 **Insight:** el perfil va dentro del ClientHello firmado → si un espía lo rebaja a "clásico", la firma no cuadra.

⚠️ **Ojo:** HQC es más pesado → 17 KB de handshake frente a 6 KB. La agilidad tiene un coste en ancho de banda.

📌 Hechos ✅: NIST eligió HQC como respaldo de ML-KEM ([NIST IR 8545](https://doi.org/10.6028/NIST.IR.8545), marzo 2025). liboqs lo desactivó en 0.13 por un fallo y lo reactivó en 0.16 (lo comprobé en su `alg_support.cmake`).

🔗 **Lo relaciono con:** Fase 3 → mi ML-KEM interopera con liboqs. Fase 7 → ProVerif.

✅ **Conclusión:** la defensa real = híbrido hoy + agilidad para mañana.
