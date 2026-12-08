# 🗞️ 04 · Diciembre de 2026

![Timeline de diciembre de 2026](diagrams/timeline_dic2026.png)

![Qué está afectado y qué no](diagrams/afectado.png)

## 🧠 Lo que aprendí de cómo se propaga un rumor

```mermaid
flowchart LR
  A["💬 Hilo en X: la IA rompe RSA-2048"] --> B["🔁 Retuits y caída del bitcoin"]
  B --> C{"¿Fuente primaria?"}
  C -- "NIST · NSA · CIRG" --> D["❌ Nadie lo ha roto"]
  C -- "Ninguna" --> E["🟡 Sigue siendo rumor"]
```

- ✅ Verifico en la **fuente primaria**, no en el hilo.
- 🟡 Un experto interpretando ≠ un anuncio oficial (Valsorda).
- ❌ "Me han dicho que…" sin detalles = rumor, lo diga quien lo diga (Schneier).

⚠️ **Ojo, corrijo mi tabla inicial:**

- La declaración de las empresas fue el **2/12** y la firmaron **9** (también Meta).
- FN-DSA (FIPS 206) y el borrador de HQC **aún no** están publicados.

📚 Todo con fuente y fecha → [sources.md](sources.md)
