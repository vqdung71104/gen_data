# Step 6: QA Validator

Scans `../output/`, validates file counts and file sizes, computes MD5 hashes, and reports duplicate status.

## Execute

```powershell
python validator.py --expected-min 20
python validator.py --expected-min 500
```

## Verify

The script writes `../output/qa_report.md` with a markdown table containing ID, filename, size, MD5, and duplication status.
