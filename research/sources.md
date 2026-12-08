# 📚 Fuentes

<!-- Generado por `python run.py --fase 1` desde cryptoserac/investigacion/datos.py: edita allí. -->

![Fuentes por fiabilidad](diagrams/fuentes.png)

Consultadas el **07/12/2026**. ✅ leída entera · 🔎 solo buscador o no accesible.

## 🏛️ Oficial

| | Fecha | Fuente | Nota |
|---|---|---|---|
| ✅ | 11/03/2025 | [NIST selects HQC as fifth algorithm for post-quantum encryption](https://www.nist.gov/news-events/news/2025/03/nist-selects-hqc-fifth-algorithm-post-quantum-encryption) · *NIST* `nist_hqc` | HQC = respaldo de ML-KEM con otra matemática (códigos); estándar final previsto en 2027 |
| ✅ | 28/07/2026 | [Discovering cryptographic weaknesses (HAWK y AES reducido)](https://www.anthropic.com/research/discovering-cryptographic-weaknesses) · *Anthropic · Frontier Red Team* `anthropic_jul` | antecedente: sin impacto práctico en sistemas actuales |
| 🔎 | 27/10/2026 | [NIST IR 8547 · Transition to Post-Quantum Cryptography Standards](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf) · *NIST* `nist_ir8547` | RSA/ECC: obsoletos tras 2030, prohibidos tras 2035 (versión final, oct. 2026) |
| 🔎 | 30/11/2026 | [Anuncio de los 4 papers sobre criptografía de retículos](https://x.com/AnthropicAI/status/2127538548119339339) · *Anthropic (X)* `anthropic_x` |  |
| 🔎 | 01/12/2026 | [NCSC statement on recent post-quantum cryptography research](https://www.ncsc.gov.uk/sites/default/files/2026-12/NCSC-statement-on-recent-post-quantum-cryptography-research.pdf) · *NCSC (Reino Unido)* `ncsc_stmt` | el trabajo de Anthropic no amenaza ML-KEM ni ML-DSA |
| ✅ | 02/12/2026 | [NCSC advises urgent action on migration to post-quantum cryptography](https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography) · *NCSC (Reino Unido)* `ncsc_urgent` | acciones prioritarias antes del 1/1/2031 |
| ✅ | 02/12/2026 | [Joint statement on transition to post-quantum cryptography](https://openai.com/index/joint-statement-post-quantum-cryptography/) · *Amazon, Anthropic, Apple, Cloudflare, Google, Meta, Microsoft, OpenAI y Oracle* `joint_stmt` | migrar 'as soon as possible'; no nombra algoritmos ni fechas |
| ✅ | 03/12/2026 | [NIST statement on implications of recent research on cryptographic security](https://www.nist.gov/pqc/nist-statement-implications-recent-research-cryptographic-security) · *NIST* `nist_stmt` | confía en sus estándares PQC; calendario de retirada 'más agresivo', sin fechas aún |

## 🎓 Experto

| | Fecha | Fuente | Nota |
|---|---|---|---|
| ✅ | 30/11/2026 | [Initial Assessment of Anthropic's Findings on Lattice Cryptography](https://cirg.org/statements/1/) · *Cryptography Incident Review Group (21 criptógrafos)* `cirg` | ataque cuántico 'galáctico'; recomienda seguir migrando e híbridos de matemáticas distintas |
| ✅ | 01/12/2026 | [Answering your questions about Anthropic's lattice cryptography results](https://blog.trailofbits.com/2026/12/01/answering-your-questions-about-anthropics-lattice-cryptography-results/) · *Trail of Bits* `trailofbits` | 'no immediate action' para ML-KEM, ML-DSA o FN-DSA |
| ✅ | 01/12/2026 | [Anthropic Lattice Attack: What It Means for ML-KEM](https://postquantum.com/post-quantum/anthropic-lattice-attack-ml-kem/) · *PostQuantum.com (Marin Ivezic)* `postquantum` | ML-KEM-768 como mínimo para lo nuevo |
| ✅ | 02/12/2026 | [What to Make of the NSA Advisory](https://words.filippo.io/nsa-advisory/) · *Filippo Valsorda* `valsorda` | SU lectura: curvas de 256 bits 'likely broken or significantly weaker' |
| ✅ | 04/12/2026 | [No Fire Yet, but Plenty of Smoke Around NIST's P-256 Elliptic Curve](https://www.bitsight.com/blog/is-nist-p-256-elliptic-curve-broken) · *Bitsight* `bitsight` | nadie ha demostrado una rotura de P-256 |
| ✅ | 07/12/2026 | [AI cryptanalysis and P-256](https://www.kaspersky.com/blog/ai-cryptanalysis-p256-2026/58863/) · *Kaspersky (Stan Kaminsky)* `kaspersky` | lista 'weaker' de Mozilla: P-256, Curve25519 y RSA-2048; Cloudflare adelanta a finales de 2027 |

## 📰 Prensa

| | Fecha | Fuente | Nota |
|---|---|---|---|
| 🔎 | 25/11/2026 | [AI labs hold unpublished crypto 'bombshells', a top theorist says](https://aiweekly.co/issues/ai-labs-hold-unpublished-crypto-bombshells-a-top-theorist) · *AI Weekly* `aaronson_cov` | cita el blog de Scott Aaronson (Shtetl-Optimized) |
| 🔎 | 30/11/2026 | [Anthropic AI and lattice-based encryption](https://www.npr.org/2026/11/30/nx-s1-6058206/anthropic-ai-lattice-advanced-encryption) · *NPR* `npr` | no accesible el 7/12 (sin respuesta) |
| 🔎 | 02/12/2026 | [NSA urges immediate post-quantum migration](https://thehackernews.com/2026/12/nsa-urges-immediate-post-quantum.html) · *The Hacker News* `thn_nsa` | no accesible el 7/12 (HTTP 403) |
| ✅ | 03/12/2026 | [Leading tech companies back faster shift to post-quantum cryptography](https://thequantuminsider.com/2026/12/03/leading-tech-companies-back-faster-shift-to-post-quantum-cryptography/) · *The Quantum Insider* `tqi` |  |
| ✅ | 03/12/2026 | [AI cryptography discoveries: post-quantum live updates](https://www.precursorsecurity.com/blog/ai-cryptography-discoveries-post-quantum-live-updates) · *Precursor Security* `precursor` | directo actualizado hasta el 7/12 |
| ✅ | 04/12/2026 | [Calm the FUD down and use post-quantum cryptography, says former NSA cyber boss](https://www.theregister.com/security/2026/12/04/calm-the-fud-down-and-use-post-quantum-cryptography-says-former-nsa-cyber-boss/5314463) · *The Register* `register_joyce` | Rob Joyce (LinkedIn, 3/12): 'There is no break of RSA' |
| ✅ | 04/12/2026 | [Google Chrome to block ECDSA P-256 CA certs amid cryptography warnings](https://www.bleepingcomputer.com/news/security/google-chrome-to-block-ecdsa-p-256-ca-certs-amid-cryptography-warnings/) · *BleepingComputer* `bleeping_chrome` | Chrome: CAs con clave P-256 sin confianza desde el 15/03/2027 |
| ✅ | 04/12/2026 | [Was RSA broken? What is confirmed (December 2026)](https://cve.tools/blog/was-rsa-broken-what-is-confirmed-december-2026) · *CVE Tools* `cvetools` | 'RSA-2048 has not been broken' |
| ✅ | 05/12/2026 | [NIST plans faster phaseout of quantum-vulnerable cryptography](https://www.biometricupdate.com/202612/nist-plans-faster-phaseout-of-quantum-vulnerable-cryptography) · *Biometric Update* `biometric` | orden ejecutiva de EE. UU. (jun. 2026): 31/12/2030 y 31/12/2031 |
| 🔎 | 05/12/2026 | [Anthropic, OpenAI confirm flaws in cryptography securing the internet](https://www.bleepingcomputer.com/news/security/anthropic-openai-confirm-flaws-in-cryptography-securing-the-internet/) · *BleepingComputer* `bleeping_oa` |  |
| ✅ | 07/12/2026 | [CERT-In calls for post-quantum cryptography: why it matters](https://www.medianama.com/2026/12/223-cert-in-advisory-post-quantum-encryption/) · *MediaNama* `medianama` | aviso crítico CERT-In del 4/12 (CIAD-2026-0063), riesgo HNDL |

## 💬 Rumor

| | Fecha | Fuente | Nota |
|---|---|---|---|
| 🔎 | 25/11/2026 | Hilos en X: 'un laboratorio de IA ha roto RSA-2048' · *redes sociales* `x_rumor` | sin ninguna evidencia; desmentido por fuentes primarias |

