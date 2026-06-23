# Step 3: Matrix Builder

Builds conflict-free regulatory payloads by combining topic, department, floor, and zone dimensions.

The builder evaluates restricted-zone constraints before selecting paragraphs. When a conflict is detected, zone-specific override text is selected from `../step1_config_manager/master_config.json`.

## Execute

```powershell
python matrix_generator.py --mode sample
python matrix_generator.py --mode full
```

## Verify

Generated payloads appear in `../output/matrix_payloads/`. Each JSON file includes a `conflict_log` array describing any overrides applied.
