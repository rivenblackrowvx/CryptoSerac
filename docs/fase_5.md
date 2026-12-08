# Fase 5 · ⭐ Canal lateral por tiempo (estilo KyberSlash)

> Mi ML-KEM es correcto… pero ¿cuánto tarda? → el cronómetro filtra la clave.

```c
((w << 10) + q/2) / q                    // vulnerable: divide un dato secreto
((w << 10) + 1665) * 1290167 >> 32       // corregida: multiplica y desplaza
```

![Test t de Welch](../demo/assets/fase5_tvla.png)

| | núcleo E · div | núcleo E · corregida | núcleo P · div |
|---|---:|---:|---:|
| \|t\| (umbral 4,5) | 369 | 0,6 | 13,6 (< 1 ciclo) |
| clave (oráculo reducido) | 256/256 | 15/256 | 15/256 |

![Clave recuperada](../demo/assets/fase5_clave.png)

![¿Hace falta preparar la CPU?](../demo/assets/fase5_modos.png)

⚠️ **Ojo:** contra la víctima completa recupero 71/256 → el 256/256 es con un **oráculo reducido** (un coeficiente por consulta).

🛡️ Reducción de ruido (afinidad de núcleo, governor, turbo) → `scripts/modo_medicion.py` la describe, pero el código **nunca** cambia la configuración de la CPU por su cuenta.

🎬 [clip de la fase](../demo/clips/fase_5.mp4) · 📝 [apunte](../research/notes/fase_5.md) · versión larga en la etiqueta git `v1`
