# 🧭 05 · Roadmap: ahora vs Q-Day

![Ahora vs Q-Day](diagrams/roadmap.png)

## 📅 Glaciar S.L. (pyme ficticia, 40 personas)

```mermaid
gantt
  title Glaciar S.L. · migración post-cuántica
  dateFormat YYYY-MM-DD
  axisFormat %m/%y
  section Inventario
  CBOM de servidores y certificados   :a1, 2027-01-04, 2027-02-26
  Clasificar datos por vida útil      :a2, 2027-03-01, 2027-03-31
  section Urgente
  CA sin P-256 · Chrome 15/03/2027    :crit, b1, 2027-01-04, 2027-03-12
  section Híbridos
  TLS con X25519MLKEM768              :c1, 2027-03-01, 2027-05-31
  SSH con mlkem768x25519              :c2, 2027-04-01, 2027-05-31
  VPN · plan con el proveedor         :c3, 2027-06-01, 2027-09-30
  section Agilidad
  Algoritmos en configuración         :d1, 2027-06-01, 2027-10-31
  section PQC completa
  Firmas ML-DSA en PKI interna        :e1, 2027-11-01, 2028-06-30
  Retirar RSA y ECC                   :e2, 2028-07-01, 2029-12-31
```

## ✅ Checklist blue team

![Checklist blue team](diagrams/checklist_blue_team.png)

🖨️ [Versión PDF para imprimir](diagrams/checklist_blue_team.pdf)

💡 **Insight:** el primer paso no es criptografía → es **inventario**. No protejo lo que no sé que tengo.
