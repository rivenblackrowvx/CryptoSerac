# 📝 Apunte · Fase 5 · Canal lateral

![Modos de CPU](../../demo/assets/fase5_modos.png)

💭 **Reflexión:** el algoritmo era correcto (240/240 del NIST) y aun así filtra la clave → "correcto" ≠ "seguro".

❓ **Duda que tuve:** ¿hace falta preparar la CPU? → repetí la medida **sin tocar nada** (powersave + turbo). Núcleo E: |t| = 361, igual que con modo medición (369).

💡 **Insight:** la fuga **mínima** del núcleo P (13,6, menos de 1 ciclo) desaparece sin preparar la CPU (0,3). El ruido esconde las fugas pequeñas, no las grandes.

⚠️ **Ojo:** que no se vea con ruido ≠ que no exista. Un atacante paciente mide más.

🔗 **Lo relaciono con:** KyberSlash (2024) → mismo patrón, `/ q` con datos secretos. Fase 2 → Barrett.

✅ **Conclusión:** la defensa no es "medir con ruido" → es no operar con secretos en instrucciones de tiempo variable.
