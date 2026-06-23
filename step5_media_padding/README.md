# Step 5: Media Padding

Renders regulatory payload text onto image layouts and optionally pads files with zero-byte blocks while keeping file size below 50 MiB.

Image formats:

`BMP`, `GIF`, `JPEG`, `JPG`, `PNG`, `TIF`, `TIFF`, and `WEBP`.

## Execute

```powershell
python media_padder.py --mode sample --padding none
python media_padder.py --mode full --padding production
```

## Padding Modes

- `none`: create images without padding.
- `bounded`: append padding using CLI min/max MiB values.
- `production`: append padding using `target_bytes = random.randint(5, 48) * 1024 * 1024`.

## Verify

Generated media files appear in `../output/media/`. Run step 6 to validate file size and duplicate status.
