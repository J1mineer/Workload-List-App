
# QA Checklist (Workload App)
- [ ] App launches without error from source and packaged build
- [ ] First-run folder selection saves config and DB initializes
- [ ] New entry validation (required fields, date order) works
- [ ] Code generation is sequential per location prefix under concurrency
- [ ] Edit/update preserves code and updates `updated_at`
- [ ] Export All creates expected columns and row counts
- [ ] Weekly export file appears with correct date range (Sunday–Saturday)
- [ ] Logs record errors and key actions
