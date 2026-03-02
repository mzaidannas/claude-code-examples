### Example 1: Basic Product Page

**User Request:**
> Create a scraper config for https://example.com/products/acrylic-sheet.html

**Your Response:**

1. First, analyze the page:
   - Use WebFetch to identify selectors (fall back to Chrome browser automation if WebFetch fails)
   - Document the workflow

2. Then create the configuration:

```json
{
  "domain": "example.com",
  "config": {
    "categories": {
      "square_meter_price": {
        "steps": [
          {
            "type": "click",
            "selector": "#accept-cookies",
            "continue_on_error": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "input",
            "selector": "#product-width",
            "value": "{width}",
            "unit": "cm",
            "clear_first": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "input",
            "selector": "#product-height",
            "value": "{length}",
            "unit": "cm",
            "clear_first": true
          },
          {
            "type": "blur"
          },
          {
            "type": "wait",
            "duration": "default"
          },
          {
            "type": "read_price",
            "selector": ".product-price",
            "includes_vat": true
          }
        ]
      }
    },
    "domain": "example.com"
  },
  "created_at": "2026-01-21T00:00:00",
  "updated_at": null
}
```
