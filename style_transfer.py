
import torch
import torch.nn as nn
from PIL import Image
from torchvision import transforms
import net
import function
import os

# Select device
DEVICE = torch.device(
    "cuda" if torch.cuda.is_available() else "cpu"
)

# Load pretrained models only once
vgg = net.vgg
decoder = net.decoder

vgg.load_state_dict(
    torch.load("models/vgg_normalised.pth", map_location=DEVICE)
)

decoder.load_state_dict(
    torch.load("models/decoder.pth", map_location=DEVICE)
)

# Keep required VGG layers
vgg = nn.Sequential(*list(vgg.children())[:31])

vgg = vgg.to(DEVICE).eval()
decoder = decoder.to(DEVICE).eval()

# Image transformation
transform = transforms.ToTensor()


def load_image(path):

    with Image.open(path) as img:
        image = img.convert("RGB")

    # Resize while maintaining aspect ratio
    image.thumbnail((256, 256), Image.Resampling.LANCZOS)

    return transform(image).unsqueeze(0).to(DEVICE)


def run_style_transfer(
    content_path,
    style_path,
    output_path,
    alpha=1.0
):

    # Load images
    content = load_image(content_path)
    style = load_image(style_path)

    # Fast inference without gradient calculations
    with torch.inference_mode():

        content_features = vgg(content)
        style_features = vgg(style)

        target = function.adaptive_instance_normalization(
            content_features,
            style_features
        )

        target = (
            alpha * target +
            (1 - alpha) * content_features
        )

        output = decoder(target)

    # Convert output into image
    output = output.squeeze(0).cpu().clamp(0, 1)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    transforms.ToPILImage()(output).save(output_path)

    return output_path
