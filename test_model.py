
import torch
import net

device = torch.device("cpu")

print("Loading VGG model...")

net.vgg.load_state_dict(
    torch.load(
        "models/vgg_normalised.pth",
        map_location=device
    )
)

print("VGG model loaded successfully!")

print("Loading Decoder model...")

net.decoder.load_state_dict(
    torch.load(
        "models/decoder.pth",
        map_location=device
    )
)

print("Decoder model loaded successfully!")

print("Both AdaIN models are ready!")
