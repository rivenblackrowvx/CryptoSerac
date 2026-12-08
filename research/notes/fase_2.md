# 📝 Apunte · Fase 2 · Anillos y NTT

![LWE con números reales](../../demo/assets/fase2_lwe.png)

💭 **Reflexión:** LWE es un sistema lineal con ruido. Sin ruido → la eliminación gaussiana devuelve el secreto (3, 1, 4). Con ruido de ±2 → (84, 96, 45), sin relación con el secreto.

❓ **Duda que tuve:** ¿por qué 7 capas y no 8? → 3329 no tiene raíces 512-ésimas. La NTT de ML-KEM es **incompleta** y termina multiplicando parejas.

💡 **Insight:** no necesito probar todos los polinomios. La multiplicación es bilineal → si coincide en los 65.536 pares de monomios, coincide siempre.

⚠️ **Ojo:** con n = 16 la NTT es **más lenta**. El coste fijo pesa más que lo que ahorra.

🔗 **Lo relaciono con:** Fase 1 → Shor busca periodos y los retículos no los tienen. Y la división `/ q` → Fase 5 (KyberSlash).

✅ **Conclusión:** sin la NTT, ML-KEM sería demasiado lento para usarse.
