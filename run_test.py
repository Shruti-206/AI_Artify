
import os
from style_transfer import run_style_transfer

upload_folder = "static/uploads"
output_folder = "static/outputs"

os.makedirs(output_folder, exist_ok=True)

images = [
    file for file in os.listdir(upload_folder)
    if file.lower().endswith((".jpg", ".jpeg", ".png"))
]

if len(images) < 2:
    print("Please upload two images first!")
else:
    content_path = os.path.join(upload_folder, images[0])
    style_path = os.path.join(upload_folder, images[1])

    output_path = os.path.join(
        output_folder, "artify_result.png"
    )

    print("Content image:", content_path)
    print("Style image:", style_path)

    run_style_transfer(
        content_path,
        style_path,
        output_path
    )

    print("Artwork generated successfully!")
    print("Saved at:", output_path)
