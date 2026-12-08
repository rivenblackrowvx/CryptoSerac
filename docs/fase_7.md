# Fase 7 · Verificación formal (ProVerif)

> Los tests prueban casos. ProVerif prueba **todos** los ataques de un atacante que es la red (Dolev-Yao).

![Tabla de ProVerif](../demo/assets/fase7_tabla.png)

- ✅ Q-Day (Shor rompe curva **y** ECDSA) → el perfil A sigue secreto y autenticado. La propiedad híbrida.
- ✅ Cae también ML-KEM → perfil C (HQC) aguanta. Downgrade a clásico → imposible: el perfil va firmado.
- 🔴 Dos versiones rotas a propósito → ProVerif dibuja el hombre en medio:

![Traza sin firma](../demo/assets/fase7_ataque.png)

![Traza solo ECDSA](../demo/assets/fase7_ataque_qday.png)

💡 **Insight:** contra el HNDL (pasivo) la firma no salva nada (escenario 3). Contra un atacante **activo** con Shor, sí: por eso la firma también es híbrida.

⚠️ **Ojo:** ProVerif demuestra el **diseño** en un modelo simbólico, no mi Python. Un test de mutación comprueba que el modelo no es complaciente.

🎬 [clip de la fase](../demo/clips/fase_7.mp4) · 📝 [apunte](../research/notes/fase_7.md) · versión larga en la etiqueta git `v1`
