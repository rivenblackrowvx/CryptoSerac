# 📝 Apunte · Fase 0 · Entorno

![Mi CPU: 2 núcleos P + 8 E](../../demo/assets/fase0_hardware.png)

💭 **Reflexión:** antes de cronometrar nada tengo que conocer la máquina. Una VM mete ruido → la fuga de la Fase 5 se esconde.

❓ **Duda que tuve:** ¿por qué fijar la medida a un núcleo? → mi CPU es **híbrida**. El `div` no tarda igual en un núcleo P que en uno E.

💡 **Insight:** la identidad visual también es código → logo, banner y paleta salen de `cryptoserac/identidad.py`. Nadie los retoca a mano.

⚠️ **Ojo:** governor `powersave` + turbo activo = ruido. Solo lo cambio en la Fase 5, y pidiendo permiso.

🔗 **Lo relaciono con:** blue team → primero inventariar, luego proteger. Es lo mismo que hará el CBOM de la Fase 8.

✅ **Conclusión:** laboratorio listo, en bare metal y muy lejos del límite de 20 GB.
