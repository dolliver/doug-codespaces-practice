# Feature: Launch billing in Ireland and Spain

**Labels:** feature, international, billing, epic
**Requested by:** PM, International Expansion

We are opening in Ireland (Q1) and Spain (Q2). Today every invoice gets US sales tax
of 8.25% and is in dollars.

What we need:
- Each firm bills in its country's currency (EUR for IE and ES; USD stays for US firms).
- Tax depends on the firm's country: Ireland VAT 23%, Spain IVA 21%. US firms keep today's behaviour.
- Adding the next country (UK, Australia) should be configuration, not a code change.
- Spain and Ireland require **gapless, sequential invoice numbers per firm and per year**
  (for example `2027-0001`, `2027-0002`). A number can never be reused or skipped,
  even if two invoices are created at the same time.
- The invoice must store the tax rate it used, so old invoices don't change if a rate changes.

Out of scope for now: reverse charge for B2B across EU borders, IRPF withholding in Spain.
Please share the plan before building.
