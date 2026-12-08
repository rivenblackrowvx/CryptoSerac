# Después: endurecido con PQC

18 hallazgos · 🔴 0 · 🟡 5 · 🟢 13 · **28 % vulnerable** (rojo + ámbar)


## 🟡 Planificar la migración (5)

| objetivo | qué | algoritmo | por qué | qué hacer |
|---|---|---|---|---|
| laboratorio · TLS | TLS · certificado | `P-384` | P-384: puente recomendado (ataque cuántico: Shor) | puente clásico (NSA, CERT-In) |
| laboratorio · SSH | SSH · firma de host | `ssh-ed25519` | Ed25519: firma clásica de curva (Shor) | aún no hay firma PQC en OpenSSH/WebPKI: vigilar y migrar en cuanto la haya |
| laboratorio · SSH | SSH · clave de host | `Ed25519` | Ed25519: firma clásica de curva (Shor) | aún no hay firma PQC en OpenSSH/WebPKI: vigilar y migrar en cuanto la haya |
| claves/ssh_host_ed25519_key.pub | fichero · clave pública | `Ed25519` | Ed25519: firma clásica de curva (Shor) | aún no hay firma PQC en OpenSSH/WebPKI: vigilar y migrar en cuanto la haya |
| claves/tls_cert.pem | fichero · certificado | `P-384` | P-384: puente recomendado (ataque cuántico: Shor) | puente clásico (NSA, CERT-In) |

## 🟢 Bien (13)

| objetivo | qué | algoritmo | por qué | qué hacer |
|---|---|---|---|---|
| laboratorio · TLS | TLS · versión | `TLSv1.3` | TLS 1.3: el único con grupos híbridos PQC | sin cambios |
| laboratorio · TLS | TLS · grupo | `X25519MLKEM768` | X25519MLKEM768: híbrido con ML-KEM-768, aguanta el HNDL | estándar de facto, en híbrido |
| laboratorio · TLS | TLS · grupo | `SecP384r1MLKEM1024` | SecP384r1MLKEM1024: híbrido con ML-KEM-1024 | máximo nivel (CNSA 2.0) |
| laboratorio · TLS | TLS · suite | `TLS_AES_256_GCM_SHA384` | TLS_AES_256_GCM_SHA384: AEAD de 256 bits | usar por defecto |
| laboratorio · TLS | TLS · firma del certificado | `ecdsa-with-SHA384` | ecdsa-with-SHA384: hash de la firma correcto | sin cambios |
| laboratorio · SSH | SSH · kex | `mlkem768x25519-sha256` | mlkem768x25519-sha256: híbrido con ML-KEM-768, aguanta el HNDL | estándar de facto, en híbrido |
| laboratorio · SSH | SSH · kex | `mlkem1024nistp384-sha384` | mlkem1024nistp384-sha384: híbrido con ML-KEM-1024 | máximo nivel (CNSA 2.0) |
| laboratorio · SSH | SSH · cifrado | `chacha20-poly1305@openssh.com` | chacha20-poly1305@openssh.com: 256 bits, AEAD o CTR | usar por defecto |
| laboratorio · SSH | SSH · cifrado | `aes256-gcm@openssh.com` | aes256-gcm@openssh.com: 256 bits, AEAD o CTR | usar por defecto |
| laboratorio · SSH | SSH · MAC | `hmac-sha2-512-etm@openssh.com` | hmac-sha2-512-etm@openssh.com: SHA-2 o UMAC-128 | sin cambios |
| claves/ssh_host_ed25519_key | fichero · clave privada | `OpenSSH` | clave privada OpenSSH: inventariada (contenido no leído) | sin cambios |
| claves/tls_cert.pem | fichero · firma del certificado | `ecdsa-with-SHA384` | ecdsa-with-SHA384: hash de la firma correcto | sin cambios |
| claves/tls_clave.pem | fichero · clave privada | `PKCS#8` | clave privada PKCS#8: inventariada (contenido no leído) | sin cambios |

_Generado por CryptoSerac (Fase 8). Proyecto educativo: el semáforo sigue el ranking de la Fase 1 (diciembre de 2026). No sustituye a una auditoría._
