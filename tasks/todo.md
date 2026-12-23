# Weight history (2.0.4)

Match PetRecs' weight log: dated entries, lbs/kg, optional notes, current weight
and change, unit switch, chart from two entries up, edit and delete.

- [x] `WeightEntry` model + migration (guarded: `create_all()` runs before `flask db upgrade`)
- [x] Parsing/conversion helpers in `utils/weight.py`
- [x] Add / edit / delete routes (admin, doctor)
- [x] Dog page card (summary, chart, history); Edit Dog card (history actions, add form)
- [x] Startup survives gunicorn workers racing to create the new table
- [x] Tests, README, version, changelog; check in a browser

### Review
- Startup race was real: 9 of 510 simulated worker boots failed with "table already exists"; 0 of 510 after `_create_tables()` retries
- Migration checked with `flask db upgrade` on a copy of the dev database
- Checked in a browser at desktop and phone widths: add, edit form, delete, unit switch, chart hover
- Suite: 96 passed (was 52)
