# 📝 Apunte · Fase 8 · Escáner CBOM

![Lo que cambié](../../demo/assets/fase8_cambios.png)

💭 **Reflexión:** endurecer no fue programar. Fue cambiar listas de algoritmos, regenerar claves y un `chmod 600`.

❓ **Duda que tuve:** ¿cómo saber si un servidor ofrece ML-KEM sin autenticarme? → En SSH, el KEXINIT viaja en claro antes de todo. En TLS, ofrezco un solo grupo y miro cuál se negocia.

⚠️ **Ojo:** un servidor TLS 1.2 al que pido solo `X25519MLKEM768` no falla → cae a DHE. Cuenta solo si el negociado ES el pedido.

⚠️ **Ojo 2:** la política criptográfica del sistema bloquea las firmas SHA-1 → TLS 1.0 parecía "no soportado". Era la configuración de OpenSSL, no un fallo del escáner.

💡 **Insight (🟡 interpretación mía):** el % vulnerable no llega a 0 → las firmas no tienen relevo PQC aún. Inventario = saber también lo que no se puede arreglar hoy.

🔗 **Lo relaciono con:** Fase 1 → mismo ranking; Fase 6 → el híbrido que monté a mano, aquí en OpenSSH y OpenSSL.

✅ **Conclusión:** rojos 10 → 0 y vulnerable 74 % → 28 %, sin tocar una línea de código.
