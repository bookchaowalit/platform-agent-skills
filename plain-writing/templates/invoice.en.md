---
doc_type: invoice
status: template
lang: en
title: Invoice
brand: "[Brand]"
doc_id: "[INV-year-number]"
date: "[Issue date, like 2027-01-05]"
due: "[Due date, like 2027-01-12]"
# Only for a seller who is registered for VAT:
# vat_registered: yes
seller:
  - "[Seller's legal name]"
  - "[Seller's address]"
  - "Tax ID [number]"
  - "[Email] · [Phone]"
client:
  - "[Client's legal name]"
  - "[Client's address]"
  - "Tax ID [number, or delete this line]"
---

# Invoice

Reference: [quotation or contract number] · Payment [n] of [total]

```items
currency: USD
[Work and payment stage] | 1 | [price]
[Next line, or delete it] | [quantity and unit] | [unit price]
```

## How to pay

| Detail | Value |
|---|---|
| Bank | [Bank name and SWIFT code] |
| Account name | [Account name] |
| Account number | [Account number] |

Please quote the invoice number with your transfer and send the slip to [email]. This is not a tax invoice or a receipt.
