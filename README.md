<p align="center">
  <img src="assets/banner.png" alt="CryptoSerac · post-quantum cryptography lab" width="800">
</p>

<p align="center">
  <a href="https://github.com/rivenblackrowvx/CryptoSerac/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/rivenblackrowvx/CryptoSerac/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/licencia-MIT-5FB4E0"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-5FB4E0">
  <img alt="ML-KEM FIPS 203" src="https://img.shields.io/badge/ML--KEM-FIPS%20203-12344F">
</p>

<p align="center">
  <img src="demo/cryptoserac.gif" alt="El serac cae, la clave se revela midiendo el tiempo y el Q-Day lee la sesión clásica pero no la híbrida" width="720">
  <br><sub><a href="demo/final_demo.mp4">vídeo completo</a></sub>
</p>

**CryptoSerac** es mi proyecto de investigación personal sobre criptografía post-cuántica. Implemento ML-KEM desde cero, lo ataco, lo combino con lo clásico y lo llevo a mis servidores.
Un serac parece sólido durante años… y cae de golpe. Como RSA y ECC el Q-Day.

## Por qué lo hice

Estudio Ingeniería Informática y quería entender de verdad la criptografía y los ordenadores cuánticos, no solo leer titulares. Me enganchó del todo el revuelo de finales de 2026: incidentes y alarmas alrededor de bitcoin, que firma con curvas elípticas, y avisos de grandes empresas y agencias. Quise separar hechos de rumores y comprobarlo con mi propio código.

![CryptoSerac en una imagen: las 11 fases conectadas, cada una con su dato real](demo/infografia.png)

## Arquitectura

```mermaid
flowchart LR
    subgraph Construir
        MATH["Fase 2 · math/<br/>Z_q · R_q · NTT"] --> MLKEM["Fase 3 · mlkem/<br/>ML-KEM 512/768/1024"]
    end
    subgraph Atacar
        CLASICO["Fase 4 · classic_attacks/<br/>RSA · ECC · Shor · ECB · nonce"]
        SC["Fase 5 · sidechannel/<br/>víctima en C · TVLA"]
    end
    subgraph Defender
        HYB["Fase 6 · hybrid/<br/>X25519 + ML-KEM · HQC"] --> PV["Fase 7 · formal/<br/>ProVerif"]
        SCAN["Fase 8 · scanner/<br/>TLS · SSH → CBOM"]
    end
    INV["Fase 1 · investigacion/<br/>ranking · timeline"] --> SCAN
    MLKEM --> HYB
    SC -. ataca .-> MLKEM
    NIST[("vectores NIST")] -. valida .-> MLKEM
    MLKEM & CLASICO & SC & HYB & PV & SCAN --> DATOS[("demo/assets<br/>datos medidos")]
    DATOS --> WEB["Fase 9 · web/<br/>dashboard"]
    DATOS --> VID["Fase 10 · vídeo"]
```

## Resultados

![Tres cifras del proyecto y qué hacer ahora frente al Q-Day](demo/assets/fase10_cierre.png)

| ![Clave recuperada midiendo el tiempo](demo/assets/fase5_clave.png) | ![Benchmarks C contra C](demo/assets/fase9_benchmarks.png) |
|---|---|
| ![Q-Day: sesión clásica descifrada, híbrida a salvo](demo/assets/fase6_hndl.png) | ![Inventario antes y después de endurecer](demo/assets/fase8_donut.png) |

## Diciembre de 2026

| ![Ranking semáforo de algoritmos](research/diagrams/ranking.png) | ![Timeline de diciembre de 2026](research/diagrams/timeline_dic2026.png) |
|---|---|

→ [Mi investigación, con fuentes](research/README.md)

## Ahora vs Q-Day

![Qué hago ahora y qué haré el Q-Day](research/diagrams/roadmap.png)

## Lo que he aprendido

- 🧮 Sin la NTT, ML-KEM sería demasiado lento para usarse.
- ⏱️ Un algoritmo correcto puede filtrar la clave por el tiempo de ejecución.
- 🤝 El híbrido aguanta mientras quede una pieza en pie.
- 🛡️ Migrar empieza por el inventario, y cuesta bytes, no CPU.

→ [Mis reflexiones](research/06_reflexiones.md) · [apuntes por fase](research/README.md)

## Fases

| | Fase | Qué demuestra |
|---:|---|---|
| 0 | 🖥️ [Entorno](docs/fase_0.md) | medir exige bare metal |
| 1 | 🔎 [Investigación](docs/fase_1.md) | hecho, interpretación, rumor |
| 2 | 🧮 [Matemáticas](docs/fase_2.md) | NTT = velocidad |
| 3 | 🔐 [ML-KEM](docs/fase_3.md) | vectores NIST |
| 4 | 🔨 [Por qué migrar](docs/fase_4.md) | RSA, Shor, malos usos |
| 5 | ⏱️ [Canal lateral](docs/fase_5.md) | la implementación filtra |
| 6 | 🤝 [Híbrido](docs/fase_6.md) | Q-Day: híbrido aguanta |
| 7 | 📐 [ProVerif](docs/fase_7.md) | el diseño, probado |
| 8 | 🛡️ [Inventario CBOM](docs/fase_8.md) | mis servidores, endurecidos |
| 9 | 📊 [Benchmarks](docs/fase_9.md) · [dashboard](web/index.html) | migrar cuesta bytes |
| 10 | 🎬 [Vídeo y cierre](docs/fase_10.md) | revisar antes de publicar |

## Estructura

```
cryptoserac/   math · mlkem · classic_attacks · sidechannel · hybrid · formal · scanner · investigacion
benchmarks/    comparativa y generador del dashboard
web/           dashboard estático (Plotly)
demo/          vídeo final, clips por fase, datos medidos (assets/) y escenas
docs/          una página por fase · conceptos · mejoras
research/      investigación con fuentes, diagramas y apuntes por fase
config/        lista blanca del escáner
scripts/       entorno, almacenamiento e instalación de dependencias
tests/         pytest + hypothesis
```

> [!WARNING]
> **Proyecto educativo. No usar en producción. Don't roll your own crypto.**
> Ataques solo contra mi código, en local.

[Fuentes](research/sources.md) · [Conceptos](docs/conceptos.md) · [Mejoras futuras](docs/mejoras.md) · [MIT](LICENSE)
