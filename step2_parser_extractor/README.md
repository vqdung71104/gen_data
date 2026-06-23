# Step 2: Parser Extractor

Extracts raw text from anchor documents and converts paragraphs into tagged semantic chunks.

The extractor supports plain text, Markdown, HTML/HTM, PDF, DOCX, and common image extensions. Complex binary parsing and OCR are intentionally mocked unless optional libraries are installed, so the pipeline remains offline and executable.

## Execute

```powershell
python extractor.py --input ../anchors --output ../output/extracted_text.json
python text_pool_processor.py --input ../output/extracted_text.json --output ../output/text_pool.json
```

## Verify

Inspect `../output/extracted_text.json` for extracted paragraphs and `../output/text_pool.json` for objects containing `topic`, `scope`, and `zone_constraint` tags.
