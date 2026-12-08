# Fase 4 · Por qué migrar 🔨

> Ataco implementaciones reales, solo contra mi código y en local → para ver qué falla y por qué.

![4 formas de romper criptografía mal usada](../demo/assets/fase4_collage.png)

| Ataque | Contra | Coste | Resultado |
|---|---|---|---|
| Pollard rho | RSA-128 | ~2^(bits/4) | 12,6 min |
| baby-step giant-step | ECC de 40 bits | ~2^(bits/2) | 3 s |
| bloques repetidos | AES-ECB | 0 | la imagen se ve |
| C1 ⊕ C2 ⊕ P1 | GCM, nonce repetido | 0 | mensaje leído |

![ECC reducida atacada con BSGS](../demo/assets/fase4_ecc.png)

**Intuición:** una curva de b bits da ~b/2 bits de seguridad clásica (ley de la raíz cuadrada) → P-256 = 128, P-384 = 192. Contra Shor, ninguna.

![Shor factoriza 21](../demo/assets/fase4_shor21.png)

⚠️ **Ojo:** Shor a escala reducida en simulador (N = 15 y 21) → demuestra el método, no supone una amenaza real.

🎬 [clip de la fase](../demo/clips/fase_4.mp4) · 📝 [apunte](../research/notes/fase_4.md) · versión larga en la etiqueta git `v1`
