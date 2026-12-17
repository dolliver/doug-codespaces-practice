# Feature: e-invoicing export for Spain and Ireland

**Labels:** feature, international, billing, compliance
**Requested by:** PM, International Expansion

Spain is rolling out mandatory e-invoicing and tax-authority reporting
(Verifactu, then B2B e-invoices). EU-wide, structured invoices (EN 16931,
Peppol, Factur-X/ZUGFeRD) are becoming standard. Our invoices only exist as text.

What we need:
- When an invoice is issued in Spain, produce the record the tax authority expects
  and keep the submission status (pending, accepted, rejected with reason).
- For Ireland, an export to a Peppol/EN 16931 format that clients' AP systems accept.
- One interface with an adapter per country so we can add France, Germany, etc.
- Issued invoices can't be changed once reported; corrections are credit notes.
- A provider outage must not block a lawyer from issuing an invoice.

For the first version, a stub adapter that writes the payload to a table is fine.
Please share the design before building.
