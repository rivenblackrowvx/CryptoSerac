# 🔭 Mejoras futuras

> Lo que haría con más tiempo. Ordenado por lo que más me enseñaría.

```mermaid
mindmap
  root((CryptoSerac v3))
    Implementar
      ML-KEM en Rust
      ML-DSA FIPS 204
      SLH-DSA FIPS 205
    Atacar
      Consumo eléctrico ChipWhisperer
      Inyección de fallos en FO
      dudect sobre el C
    Verificar
      Tamarin o CryptoVerif
      Modelo computacional
    Defender
      Escáner en CI
      CBOM de dependencias
      Handshake real en Wireshark
```

| Prioridad | Mejora | Por qué |
|---|---|---|
| 1 | ML-DSA y SLH-DSA | firmas post-cuánticas propias |
| 2 | Escáner en CI | inventario continuo |
| 3 | ChipWhisperer | otro canal lateral |
| 4 | Tamarin | probar más propiedades |

🔗 Lo relaciono con: [Fase 5](fase_5.md) (canal lateral) · [Fase 8](fase_8.md) (inventario).
