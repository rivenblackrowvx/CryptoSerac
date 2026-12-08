# 📝 Apunte · Fase 4 · Por qué migrar

![ECC reducida con BSGS](../../demo/assets/fase4_ecc.png)

💭 **Reflexión:** "P-256 vs P-384" por fin tiene sentido → cada 2 bits de curva, ×2 de trabajo. Ahora lo he medido.

❓ **Duda que tuve:** BSGS a veces devuelve otra k → es una clave **equivalente** (k·P = Q igual). Firma y descifra lo mismo.

⚠️ **Ojo:** de 28 a 32 bits el salto es ×9, no ×4 → sospecho que la tabla deja de caber en la caché (🟡 hipótesis, no lo he medido).

💡 **Insight:** los 4 ataques del collage son errores de **uso** (parámetros pequeños, ECB, nonce). Ninguno rompe AES, RSA o ECC bien usados. Eso es lo que audita un blue team.

🔗 **Lo relaciono con:** Fase 1 → Chrome deja de confiar en CAs con P-256 en 2027. Fase 8 → el escáner busca justo esto.

✅ **Conclusión:** más bits ganan contra lo clásico. Contra Shor, solo otra matemática (ML-KEM).
