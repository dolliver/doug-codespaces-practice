# Feature: Localised invoice rendering

**Labels:** feature, i18n, international
**Requested by:** PM, International Expansion

Invoices should read naturally for the firm's market:
- Dates and numbers in the firm's locale (Spain: `04/03/2026`, `1.234,50 €`; Ireland: `04/03/2026`, `€1,234.50`).
- Labels translated ("Factura", "Fecha", "IVA", "Total" for Spanish).
- If a translation is missing, fall back to English and never show a blank or a key name.
- Tax label follows the country ("Sales tax", "VAT", "IVA").

A firm may later want a different invoice language from its locale (a Spanish firm
billing an English client), so please keep that possible.
