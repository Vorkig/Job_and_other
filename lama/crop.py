from pdf2image import convert_from_path
from pathlib import Path

PDF_PATH = r"I:\Python\doc_spec.pdf"
POPPLER_PATH = r"C:\poppler\poppler-25.12.0\Library\bin"

images = convert_from_path(PDF_PATH, dpi=600, poppler_path=POPPLER_PATH)
img = images[0]
w, h = img.size
print("Размер:", w, h)

left   = int(w * 0.093)
right  = int(w * 0.972)
top    = int(h * 0.02)
bottom = int(h * 0.60)

CROP_BOX = (left, top, right, bottom)
print(CROP_BOX)

img_table = img.crop(CROP_BOX)
img_table.save("page_table.png")