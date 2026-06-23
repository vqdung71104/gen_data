# Regulatory Document Assembly Pipeline

This repository contains a six-step, offline Python pipeline for generating company regulatory documents from existing anchor material. It uses rule-based extraction, conflict-aware matrix assembly, multi-format rendering, optional media generation, optional binary padding, and independent QA validation.

No LLM or external API is used. All generation is assembled from configured rules and local anchor text, keeping runtime token cost at zero.

## Repository Layout

```text
.
├── step1_config_manager/
├── step2_parser_extractor/
├── step3_matrix_builder/
├── step4_format_engine/
├── step5_media_padding/
├── step6_qa_validator/
└── output/
```

Each step owns its own executable script, `requirements.txt`, `.gitignore`, and `README.md`.

## Quick Sample Run

From the repository root:

```powershell
python step1_config_manager/config_loader.py --validate
python step2_parser_extractor/extractor.py --input anchors --output output/extracted_text.json
python step2_parser_extractor/text_pool_processor.py --input output/extracted_text.json --output output/text_pool.json
python step3_matrix_builder/matrix_generator.py --mode sample
python step4_format_engine/formatter.py --mode sample
python step5_media_padding/media_padder.py --mode sample --padding none
python step6_qa_validator/validator.py --expected-min 20
```

If `anchors/` does not exist, step 2 creates representative mock anchor content so the pipeline remains executable out of the box.

## Production Run

```powershell
python step3_matrix_builder/matrix_generator.py --mode full
python step4_format_engine/formatter.py --mode full
python step5_media_padding/media_padder.py --mode full --padding production
python step6_qa_validator/validator.py --expected-min 500
```

Production media padding may create large files. The implementation caps padded outputs below 50 MiB.

## Output Contracts

- `output/extracted_text.json`: extracted paragraphs from anchor files.
- `output/text_pool.json`: semantic paragraph pool.
- `output/matrix_payloads/*.json`: conflict-resolved document payloads.
- `output/formatted/`: DOCX, PPTX, PDF, HTML, HTM, CSV, XLS, XLSX, TXT, and MD files.
- `output/media/`: BMP, GIF, JPEG, JPG, PNG, TIF, TIFF, and WEBP image renderings.
- `output/qa_report.md`: file count, size, hash, and duplication report.

## Conflict Handling

The matrix builder evaluates restricted-zone constraints before selecting content. If a requested topic conflicts with a zone rule, it applies the zone override from `step1_config_manager/master_config.json` and records the decision in the payload metadata.
