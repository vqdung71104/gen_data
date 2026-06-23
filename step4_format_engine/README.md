# Step 4: Format Engine

Renders matrix payloads into office, data, and text formats:

`DOCX`, `PPTX`, `PDF`, `HTML`, `HTM`, `CSV`, `XLS`, `XLSX`, `TXT`, and `MD`.

Optional third-party libraries are used when installed. Lightweight fallbacks are provided for preview execution.

## Execute

```powershell
python formatter.py --mode sample
python formatter.py --mode full
```

## Verify

Rendered files appear in `../output/formatted/`. Each payload should produce ten format files.
