# Test evidence

Run the automated evidence suite with:

```bash
python3 -m unittest discover -s tests -v
```

The suite contains focused unit tests for member/item uniqueness, Normal and
Premium loan rules, active-loan availability, return behaviour, duplicate and
nonsequential historical loan IDs, CSV errors and foreign keys. Missing or
malformed CSV files show clear errors and are never overwritten. It also includes
an integration-style register → borrow → return → save → full reload test and a
pandas/matplotlib report test.

Manual demonstration cases for the presentation:

1. Start the program and show CSV data loading.
2. Register a member and confirm `data/members.csv` changes.
3. Borrow and return an item, then restart to show persisted state.
4. Temporarily rename `data/items.csv` to show the friendly startup error.
5. Choose **CSV Analytics Report** and show `reports/most_borrowed.png`.
