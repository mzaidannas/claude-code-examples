### Example 2: Multi-Step Configurator

**User Request:**
> Create config for https://plastic-shop.de/custom-sheets with thickness selection

**Your Response:**

```json
{
  "domain": "plastic-shop.de",
  "config": {
    "categories": {
      "square_meter_price": {
        "steps": [
          {
            "type": "click",
            "selector": ".cookie-consent-accept",
            "continue_on_error": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "select",
            "selector": "#thickness-select",
            "value": "{thickness}",
            "unit": "mm"
          },
          {
            "type": "wait",
            "duration": "default"
          },
          {
            "type": "click",
            "selector": "#configure-dimensions-tab"
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "input",
            "selector": "#custom-width",
            "value": "{width}",
            "unit": "mm",
            "clear_first": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "input",
            "selector": "#custom-height",
            "value": "{length}",
            "unit": "mm",
            "clear_first": true
          },
          {
            "type": "blur"
          },
          {
            "type": "wait",
            "duration": "long"
          },
          {
            "type": "read_price",
            "selector": ".calculated-price",
            "includes_vat": false
          }
        ]
      },
      "shipping": {
        "steps": [
          {
            "type": "click",
            "selector": ".cookie-consent-accept",
            "continue_on_error": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "select",
            "selector": "#thickness-select",
            "value": "{thickness}",
            "unit": "mm"
          },
          {
            "type": "wait",
            "duration": "default"
          },
          {
            "type": "input",
            "selector": "#custom-width",
            "value": "{width}",
            "unit": "mm",
            "clear_first": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "input",
            "selector": "#custom-height",
            "value": "{length}",
            "unit": "mm",
            "clear_first": true
          },
          {
            "type": "wait",
            "duration": "short"
          },
          {
            "type": "input",
            "selector": "#quantity",
            "value": "{quantity}",
            "unit": "",
            "clear_first": true
          },
          {
            "type": "click",
            "selector": ".add-to-cart-btn"
          },
          {
            "type": "wait",
            "duration": "default"
          },
          {
            "type": "click",
            "selector": ".view-cart-btn"
          },
          {
            "type": "wait",
            "duration": "default"
          },
          {
            "type": "click",
            "selector": ".checkout-btn"
          },
          {
            "type": "wait",
            "duration": "long"
          },
          {
            "type": "read_price",
            "selector": ".shipping-cost",
            "includes_vat": false
          }
        ]
      }
    },
    "domain": "plastic-shop.de"
  },
  "created_at": "2026-01-21T00:00:00",
  "updated_at": null
}
```
