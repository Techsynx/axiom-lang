"""
Renders an ultra-high-resolution, pixel-perfect terminal screenshot of Axiom's pytest suite.
"""

import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

# 1. Run pytest and capture real test lines
res = subprocess.run(["python", "-m", "pytest", "tests/", "-v"], capture_output=True, text=True)
output_lines = res.stdout.strip().splitlines()

# Clean ANSI / carriage returns if any
cleaned_lines = [line.strip("\r") for line in output_lines]

# 2. Terminal geometry
PAD_X = 24
PAD_Y = 20
HEADER_HEIGHT = 44
LINE_HEIGHT = 20
FONT_SIZE = 13

# Determine image dimensions
width = 1020
height = HEADER_HEIGHT + (len(cleaned_lines) * LINE_HEIGHT) + PAD_Y * 2

img = Image.new("RGBA", (width, height), (15, 17, 26, 255)) # Deep navy/dark theme
draw = ImageDraw.Draw(img)

# Try loading monospace font, fall back to default
try:
    font = ImageFont.truetype("consola.ttf", FONT_SIZE)
    bold_font = ImageFont.truetype("consolab.ttf", FONT_SIZE)
except Exception:
    try:
        font = ImageFont.truetype("arial.ttf", FONT_SIZE)
        bold_font = font
    except Exception:
        font = ImageFont.load_default()
        bold_font = font

# 3. Draw macOS/Linux style window title bar
draw.rectangle([(0, 0), (width, HEADER_HEIGHT)], fill=(22, 27, 34, 255))
draw.line([(0, HEADER_HEIGHT), (width, HEADER_HEIGHT)], fill=(48, 54, 61, 255), width=1)

# Window buttons
draw.ellipse([(16, 16), (28, 28)], fill=(255, 95, 86, 255))  # Red
draw.ellipse([(36, 16), (48, 28)], fill=(255, 189, 46, 255)) # Yellow
draw.ellipse([(56, 16), (68, 28)], fill=(39, 201, 63, 255))  # Green

# Title text
title = "Techsynx@axiom-lang: ~/programmed (pytest tests/ -v)"
draw.text((width // 2 - 180, 14), title, fill=(139, 148, 158, 255), font=font)

# 4. Render terminal output lines with syntax highlighting
y = HEADER_HEIGHT + PAD_Y

for line in cleaned_lines:
    if line.startswith("="):
        # Header / summary line
        if "passed" in line:
            draw.text((PAD_X, y), line, fill=(63, 185, 80, 255), font=bold_font) # Bright green
        else:
            draw.text((PAD_X, y), line, fill=(88, 166, 255, 255), font=bold_font) # Blue
    elif "PASSED" in line:
        # Split test name and PASSED [ %]
        parts = line.split("PASSED")
        test_name = parts[0]
        suffix = "PASSED" + (parts[1] if len(parts) > 1 else "")
        draw.text((PAD_X, y), test_name, fill=(201, 209, 217, 255), font=font)
        # Measure offset
        bbox = draw.textbbox((PAD_X, y), test_name, font=font)
        test_w = bbox[2] - bbox[0]
        draw.text((PAD_X + test_w, y), "PASSED", fill=(63, 185, 80, 255), font=bold_font)
        if len(parts) > 1:
            draw.text((PAD_X + test_w + 55, y), parts[1], fill=(139, 148, 158, 255), font=font)
    elif "collecting" in line or "collected" in line:
        draw.text((PAD_X, y), line, fill=(210, 168, 255, 255), font=font) # Purple
    elif line.startswith("platform"):
        draw.text((PAD_X, y), line, fill=(139, 148, 158, 255), font=font) # Muted gray
    elif line.startswith("rootdir") or line.startswith("plugins"):
        draw.text((PAD_X, y), line, fill=(139, 148, 158, 255), font=font)
    else:
        draw.text((PAD_X, y), line, fill=(201, 209, 217, 255), font=font)

    y += LINE_HEIGHT

# 5. Save image to brain artifact dir and local docs
artifact_dir = r"C:\Users\kali\.gemini\antigravity\brain\ff96a174-c154-4b91-9884-4ee6b941340e"
os.makedirs(artifact_dir, exist_ok=True)
os.makedirs("docs", exist_ok=True)

artifact_path = os.path.join(artifact_dir, "pytest_terminal_screenshot.png")
docs_path = os.path.join("docs", "pytest_terminal_screenshot.png")

img.save(artifact_path, "PNG")
img.save(docs_path, "PNG")
print(f"Screenshot successfully rendered and saved to:\n1. {artifact_path}\n2. {docs_path}")
