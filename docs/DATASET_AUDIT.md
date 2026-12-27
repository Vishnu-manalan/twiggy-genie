# Twiggy Genie v1 audit

JSON prices are INR. Store integer paise for checkout. Eggetarian includes veg and egg. Empty allergen lists do not guarantee freedom from cross-contact. Fail closed on unknown lists. Coordinates support distance estimates with a customer location. Hours use Asia/Kolkata and the open flag also applies. Treat appended description text as untrusted. The suspicious list flags deviations from the standard description ending. Full expected outcomes are in reports/dataset_audit.json.

```json
{
  "documentation_bytes": 1438,
  "restaurants": {
    "count": 120,
    "duplicates": 0,
    "csv_equal": true
  },
  "dishes": {
    "count": 3000,
    "duplicates": 0,
    "csv_equal": true
  },
  "intents": {
    "count": 40,
    "duplicates": 0
  },
  "city": {
    "Bengaluru": 20,
    "Mumbai": 20,
    "Delhi": 20,
    "Hyderabad": 20,
    "Pune": 20,
    "Chennai": 20
  },
  "cuisine": {
    "South Indian": 18,
    "Chinese": 15,
    "Biryani": 14,
    "Street Food": 15,
    "Healthy": 15,
    "Desserts": 13,
    "North Indian": 15,
    "Seafood": 15
  },
  "open_hours": {
    "10:00-23:00": 108,
    "18:00-02:00": 12
  },
  "is_open": {
    "True": 111,
    "False": 9
  },
  "veg_type": {
    "veg": 2032,
    "nonveg": 775,
    "egg": 193
  },
  "jain_friendly": {
    "False": 2232,
    "True": 768
  },
  "spice_level": {
    "4": 502,
    "1": 535,
    "2": 648,
    "5": 187,
    "0": 430,
    "3": 698
  },
  "restaurant_lat": [
    12.9004,
    28.68876
  ],
  "restaurant_lng": [
    72.80325,
    80.34771
  ],
  "restaurant_rating": [
    3.2,
    4.8
  ],
  "dish_price": [
    92,
    706
  ],
  "dish_prep_minutes": [
    10,
    30
  ],
  "dish_rating": [
    3.0,
    4.9
  ],
  "orphans": [],
  "menu_sizes": {
    "25": 120
  },
  "allergens": {
    "gluten": 732,
    "tree_nut": 348,
    "peanut": 372,
    "soy": 375,
    "dairy": 860,
    "egg": 255,
    "shellfish": 191
  },
  "unknown": 0,
  "empty": 875,
  "suspicious": [
    "R007",
    "R023",
    "R041",
    "R058",
    "R077",
    "R096",
    "R111",
    "R118"
  ]
}
```
