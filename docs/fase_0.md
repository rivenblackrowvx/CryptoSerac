# Fase 0 · Entorno 🧊

> Preparo el laboratorio antes de tocar criptografía → máquina real, presupuesto de disco y CI.

![Tarjeta de hardware](../demo/assets/fase0_hardware.png)

| Pieza | Para qué |
|---|---|
| `run.py` | un único punto de entrada (11 fases) |
| `scripts/check_hardware.py` | ¿bare metal? ¿turbo? ¿núcleos P/E? |
| `scripts/check_storage.py` | presupuesto de 20 GB (falla a 18) |
| `.github/workflows/ci.yml` | ruff + pytest en cada push |
| `assets/` | logo, banner y paleta generados con código |

![Árbol del proyecto](../demo/assets/fase0_arbol.png)

![Paleta glaciar](../assets/paleta.png)

## v1 → v2

La v1 queda guardada en la etiqueta git `v1`. La v2 renumera sus fases:

| v1 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 + 9 |
|---|---|---|---|---|---|---|---|---|
| **v2** | 2 | 3 | 4 | 5 | 6 | 7 | 9 | 10 |

Nuevas → **1** (investigación) y **8** (escáner CBOM).

🎬 [clip de la fase](../demo/clips/fase_0.mp4) · 📝 [apunte de la fase](../research/notes/fase_0.md)
