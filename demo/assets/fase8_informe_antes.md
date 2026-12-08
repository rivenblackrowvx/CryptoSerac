# Antes: servidor sin revisar

31 hallazgos · 🔴 10 · 🟡 13 · 🟢 8 · **74 % vulnerable** (rojo + ámbar)


## 🔴 Arreglar ya (10)

| objetivo | qué | algoritmo | por qué | qué hacer |
|---|---|---|---|---|
| laboratorio · TLS | TLS · versión | `TLSv1` | TLSv1 está retirado (RFC 8996, 2021) | desactivar; mínimo TLS 1.2, mejor solo 1.3 |
| laboratorio · TLS | TLS · versión | `TLSv1.1` | TLSv1.1 está retirado (RFC 8996, 2021) | desactivar; mínimo TLS 1.2, mejor solo 1.3 |
| laboratorio · TLS | TLS · grupo | `secp256r1` | P-256 (ECDSA/ECDH): bajo sospecha 🟡 (ataque cuántico: Shor) | sustituir por P-384 o híbrido; Chrome 15/03/2027 |
| laboratorio · SSH | SSH · kex | `ecdh-sha2-nistp256` | P-256 (ECDSA/ECDH): bajo sospecha 🟡 (ataque cuántico: Shor) | sustituir por P-384 o híbrido; Chrome 15/03/2027 |
| laboratorio · SSH | SSH · kex | `diffie-hellman-group14-sha1` | diffie-hellman-group14-sha1: DH clásico con SHA-1 | quitar de KexAlgorithms |
| laboratorio · SSH | SSH · firma de host | `ssh-rsa` | ssh-rsa: firma con SHA-1 | quitar de HostKeyAlgorithms |
| laboratorio · SSH | SSH · firma de host | `ecdsa-sha2-nistp256` | P-256 (ECDSA/ECDH): bajo sospecha 🟡 (ataque cuántico: Shor) | sustituir por P-384 o híbrido; Chrome 15/03/2027 |
| laboratorio · SSH | SSH · clave de host | `P-256` | P-256 (ECDSA/ECDH): bajo sospecha 🟡 (ataque cuántico: Shor) | sustituir por P-384 o híbrido; Chrome 15/03/2027 |
| claves/ssh_host_ecdsa_key.pub | fichero · clave pública | `P-256` | P-256 (ECDSA/ECDH): bajo sospecha 🟡 (ataque cuántico: Shor) | sustituir por P-384 o híbrido; Chrome 15/03/2027 |
| claves/tls_clave.pem | fichero · permisos | `644` | clave privada legible por otros usuarios (644) | chmod 600 tls_clave.pem |

## 🟡 Planificar la migración (13)

| objetivo | qué | algoritmo | por qué | qué hacer |
|---|---|---|---|---|
| laboratorio · TLS | TLS · versión | `TLSv1.2` | TLS 1.2 no negocia los grupos híbridos PQC en la práctica | dejar TLS 1.3 (con X25519MLKEM768) como principal |
| laboratorio · TLS | TLS · grupo | `x25519` | X25519: bajo sospecha 🟡 (ataque cuántico: Shor) | solo dentro de X25519MLKEM768 |
| laboratorio · TLS | TLS · grupo | `DHE-2048` | DHE-2048: Diffie-Hellman clásico (Shor) | ofrecer X25519MLKEM768 primero |
| laboratorio · TLS | TLS · suite | `ECDHE-RSA-AES256-SHA` | ECDHE-RSA-AES256-SHA: modo CBC con HMAC (Lucky13, POODLE en TLS 1.0) | solo suites AEAD (GCM o ChaCha20-Poly1305) |
| laboratorio · TLS | TLS · certificado | `RSA-2048` | RSA-2048: sin rotura pública ✅ (ataque cuántico: Shor) | migrar: NIST lo retira tras 2030 |
| laboratorio · SSH | SSH · kex | `curve25519-sha256` | X25519: bajo sospecha 🟡 (ataque cuántico: Shor) | solo dentro de X25519MLKEM768 |
| laboratorio · SSH | SSH · firma de host | `rsa-sha2-256` | rsa-sha2-256: RSA (Shor) | puente: clave de host Ed25519 o P-384 |
| laboratorio · SSH | SSH · clave de host | `RSA-2048` | RSA-2048: sin rotura pública ✅ (ataque cuántico: Shor) | migrar: NIST lo retira tras 2030 |
| laboratorio · SSH | SSH · cifrado | `aes128-ctr` | AES-128: sin cambios (ataque cuántico: Grover) | vale hoy; AES-256 para datos de vida larga |
| laboratorio · SSH | SSH · cifrado | `aes256-cbc` | aes256-cbc: modo CBC (sin autenticar) | usar AEAD: AES-256-GCM o ChaCha20-Poly1305 |
| laboratorio · SSH | SSH · MAC | `hmac-sha1` | hmac-sha1: hash viejo | hmac-sha2-512-etm@openssh.com |
| claves/ssh_host_rsa_key.pub | fichero · clave pública | `RSA-2048` | RSA-2048: sin rotura pública ✅ (ataque cuántico: Shor) | migrar: NIST lo retira tras 2030 |
| claves/tls_cert.pem | fichero · certificado | `RSA-2048` | RSA-2048: sin rotura pública ✅ (ataque cuántico: Shor) | migrar: NIST lo retira tras 2030 |

## 🟢 Bien (8)

| objetivo | qué | algoritmo | por qué | qué hacer |
|---|---|---|---|---|
| laboratorio · TLS | TLS · suite | `ECDHE-RSA-AES256-GCM-SHA384` | ECDHE-RSA-AES256-GCM-SHA384: AEAD de 256 bits | usar por defecto |
| laboratorio · TLS | TLS · firma del certificado | `sha256WithRSAEncryption` | sha256WithRSAEncryption: hash de la firma correcto | sin cambios |
| laboratorio · SSH | SSH · cifrado | `chacha20-poly1305@openssh.com` | chacha20-poly1305@openssh.com: 256 bits, AEAD o CTR | usar por defecto |
| laboratorio · SSH | SSH · MAC | `hmac-sha2-256` | hmac-sha2-256: SHA-2 o UMAC-128 | sin cambios |
| claves/ssh_host_ecdsa_key | fichero · clave privada | `OpenSSH` | clave privada OpenSSH: inventariada (contenido no leído) | sin cambios |
| claves/ssh_host_rsa_key | fichero · clave privada | `OpenSSH` | clave privada OpenSSH: inventariada (contenido no leído) | sin cambios |
| claves/tls_cert.pem | fichero · firma del certificado | `sha256WithRSAEncryption` | sha256WithRSAEncryption: hash de la firma correcto | sin cambios |
| claves/tls_clave.pem | fichero · clave privada | `PKCS#8` | clave privada PKCS#8: inventariada (contenido no leído) | sin cambios |

_Generado por CryptoSerac (Fase 8). Proyecto educativo: el semáforo sigue el ranking de la Fase 1 (diciembre de 2026). No sustituye a una auditoría._
