# 📝 Apunte · Fase 3 · ML-KEM

![Tamaños de clave](../../demo/assets/fase3_tamanos.png)

💭 **Reflexión:** escribir FIPS 203 al pie de la letra no basta → hasta que no salen los 240 vectores del NIST byte a byte, no me fío.

❓ **Duda que tuve:** ¿por qué Decaps no lanza un error con un `c` manipulado? → porque el error ya es información para el atacante. Devuelve una clave falsa: **rechazo implícito**.

💡 **Insight:** el precio de PQC es **ancho de banda**, no tiempo. ML-KEM-768 envía ×36 más bytes que X25519, pero cada mensaje cabe en un paquete.

⚠️ **Ojo:** P-384 (97 B) es el puente clásico que pide la NSA. Pero sigue cayendo con Shor.

🔗 **Lo relaciono con:** Fase 6 → perfil A (X25519 + ML-KEM-768) y perfil B (P-384 + ML-KEM-1024).

✅ **Conclusión:** mi ML-KEM es correcto, pero **no** es seguro en producción (Fase 5).
