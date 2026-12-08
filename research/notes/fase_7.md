# 📝 Apunte · Fase 7 · ProVerif

![Solo ECDSA tras el Q-Day](../../demo/assets/fase7_ataque_qday.png)

💭 **Reflexión:** escribir el modelo me obligó a decidir qué rompe el atacante. Antes, en mi cabeza, el Q-Day solo rompía X25519. Ahora también rompe ECDSA.

❓ **Duda que tuve:** si el HNDL es pasivo, ¿para qué la firma híbrida? → ProVerif lo separa: escenario 3 (pasivo, la firma no ayuda) vs. escenario 8 (activo, sin ML-DSA hay hombre en medio).

💡 **Insight (🟡 interpretación mía):** la urgencia es distinta → KEM PQC ya (lo grabado hoy se lee mañana); firma PQC antes del Q-Day (solo sirve romperla en directo).

⚠️ **Ojo:** "ProVerif dice true" puede ser un modelo demasiado bueno. Por eso el mutante: si la firma no cubre el ClientHello, aparece el ataque.

🔗 **Lo relaciono con:** Fase 6 → el downgrade que probé con bytes aquí queda demostrado.

✅ **Conclusión:** diseño verificado en 16/16 propiedades; el código lo cubren los tests.
