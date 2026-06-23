# Step 1: Config Manager

Loads and validates `master_config.json`, which is the centralized source for departments, floors, work hours, topics, document rules, late fines, and restricted-zone constraints.

## Execute

```powershell
python config_loader.py --validate
python config_loader.py --print-summary
```

## Verify

The script exits with status `0` when all required sections are present. Use `--print-summary` to confirm department, topic, zone, and output counts.
