# 📖 Glosario

<!-- Generado por `python run.py --fase 1` desde cryptoserac/investigacion/datos.py: edita allí. -->

![Mapa de la criptografía](diagrams/mapa.png)

- **AEAD** → cifrado que además autentica (si alguien toca el mensaje, se detecta). Ej.: AES-GCM.
- **AES** → cifrado simétrico por bloques, el estándar mundial; con 256 bits aguanta a Grover.
- **Ataque galáctico** → ataque que gana a los demás solo con tamaños tan grandes que nunca se usarán.
- **CA** → autoridad de certificación: firma los certificados en los que confía el navegador.
- **CBOM** → Cryptographic Bill of Materials: inventario de toda la criptografía de un sistema.
- **CIRG** → Cryptography Incident Review Group: 21 criptógrafos que evaluaron los papers de Anthropic.
- **CNSA 2.0** → suite de algoritmos de la NSA para sistemas de seguridad nacional (ML-KEM-1024, ML-DSA-87…).
- **CRQC** → ordenador cuántico criptográficamente relevante: el que de verdad rompería RSA/ECC.
- **Crypto-agility** → poder cambiar de algoritmo sin reescribir el sistema (idealmente, una línea de config).
- **Diffie-Hellman** → forma de acordar una clave secreta por un canal público.
- **ECC** → criptografía de curvas elípticas: claves pequeñas; Shor la rompe.
- **ECDSA / EdDSA** → firmas con curvas elípticas (P-256, Ed25519…).
- **FIPS 203 / 204 / 205** → estándares del NIST de 2024: ML-KEM, ML-DSA y SLH-DSA.
- **FN-DSA** → firma basada en Falcon (retículos); será el FIPS 206, aún sin publicar.
- **Grover** → algoritmo cuántico de búsqueda: reduce a la mitad los bits de la simétrica.
- **HKDF** → función que deriva claves a partir de secretos compartidos.
- **HNDL** → Harvest Now, Decrypt Later: grabar hoy tráfico cifrado para descifrarlo el Q-Day.
- **HQC** → KEM basado en códigos correctores; respaldo de ML-KEM con otra matemática.
- **Híbrido** → combinar un algoritmo clásico y uno PQC: hay que romper los dos.
- **Isogenias** → familia PQC basada en caminos entre curvas; SIKE cayó en 2022.
- **KEM** → mecanismo para encapsular una clave: sustituye al intercambio Diffie-Hellman.
- **LWE** → Learning With Errors: resolver ecuaciones lineales con un poco de ruido; base de ML-KEM.
- **ML-DSA** → firma digital post-cuántica basada en retículos (FIPS 204).
- **ML-KEM** → KEM post-cuántico basado en retículos (FIPS 203); antes se llamaba Kyber.
- **Mosca (teorema)** → si X (vida del dato) + Y (migración) > Z (Q-Day), ya voy tarde.
- **NTT** → transformada que multiplica polinomios rápido; el motor de ML-KEM.
- **P-256 / P-384** → curvas elípticas del NIST de 256 y 384 bits.
- **PKI** → toda la infraestructura de certificados, CAs y revocación.
- **PQC** → criptografía post-cuántica: algoritmos clásicos que aguantan a un ordenador cuántico.
- **Q-Day** → el día en que exista un ordenador cuántico capaz de romper RSA y ECC.
- **QKD** → distribución cuántica de claves: física, no software; NO es lo mismo que PQC.
- **Retículo** → rejilla de puntos generada por vectores base; su problema difícil sostiene ML-KEM.
- **RSA** → cifrado y firma basados en factorizar; Shor lo rompe.
- **Shor** → algoritmo cuántico que factoriza y resuelve logaritmos discretos: rompe RSA y ECC.
- **SLH-DSA** → firma post-cuántica basada solo en hashes (FIPS 205); muy conservadora.
- **TLS 1.3** → protocolo que cifra la web; donde se negocia X25519MLKEM768.
- **X25519** → intercambio de claves con la curva Curve25519; muy usado en TLS y SSH.
- **X25519MLKEM768** → intercambio híbrido X25519 + ML-KEM-768: el estándar de facto en TLS.
