# Fase 8 · Inventario criptográfico (CBOM)

> No puedo migrar a PQC lo que no sé que tengo. Primer paso blue team → inventario.

![Semáforo antes de endurecer](../demo/assets/fase8_semaforo.png)

- 🛡️ **Lista blanca** (`config/allowed_hosts.toml`) → fuera de ella, ni un paquete. Sin rangos ni comodines.
- 🔍 TLS (`openssl s_client`), SSH (leo el KEXINIT a mano) y ficheros. De una clave privada → solo tipo y permisos.
- 📦 Salida → CBOM en **CycloneDX 1.6** + informe 🟢🟡🔴 con el ranking de la Fase 1.
- 🧪 Laboratorio local sin root → mismo servidor, antes y después de endurecerlo:

![Antes y después](../demo/assets/fase8_donut.png)

⚠️ **Ojo:** lo ámbar que queda son firmas. `ssh -Q key` en mi OpenSSH 10.2 → ninguna PQC (✅ comprobado, 08/12/2026).

🎬 [clip de la fase](../demo/clips/fase_8.mp4) · 📝 [apunte](../research/notes/fase_8.md) · 🔧 [qué cambié](../demo/assets/fase8_cambios.png)
