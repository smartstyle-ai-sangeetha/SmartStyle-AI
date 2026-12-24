
from PIL import Image
import os
import torch
import numpy as np
from transformers import pipeline


# Load human parsing / segmentation model
_SEGMENTER = None


def get_segmenter():
    global _SEGMENTER

    if _SEGMENTER is None:
        _SEGMENTER = pipeline(
            "image-segmentation",
            model="mattmdjaga/segformer_b2_clothes",
            device=0 if torch.cuda.is_available() else -1
        )

    return _SEGMENTER


def transform_outfit_colour(input_path, selected_colour, output_path):

    try:
        colour = selected_colour.strip().replace("#", "")

        if len(colour) != 6:
            raise ValueError("Please select a valid HEX colour.")

        new_rgb = tuple(
            int(colour[i:i + 2], 16)
            for i in (0, 2, 4)
        )

        image = Image.open(input_path).convert("RGB")

        segmenter = get_segmenter()
        predictions = segmenter(image)

        # Clothing labels in the model
        clothing_labels = {
            "Upper-clothes",
            "Dress",
            "Coat",
            "Skirt",
            "Pants",
            "Jumpsuit",
            "Scarf"
        }

        mask = Image.new("L", image.size, 0)

        for item in predictions:
            if item["label"] in clothing_labels:
                item_mask = item["mask"].convert("L")
                mask = Image.fromarray(
                    np.maximum(
                        np.array(mask),
                        np.array(item_mask)
                    ).astype("uint8")
                )

        mask_array = np.array(mask)
        if mask_array.max() == 0:
            raise ValueError(
                "Dress was not detected. Try another clear photo."
            )

        image_array = np.array(image).astype(np.float32)

        # Preserve original clothing shadows and brightness
        brightness = (
            0.299 * image_array[:, :, 0]
            + 0.587 * image_array[:, :, 1]
            + 0.114 * image_array[:, :, 2]
        ) / 255.0

        target = np.array(new_rgb, dtype=np.float32)

        recoloured = np.zeros_like(image_array)

        for channel in range(3):
            recoloured[:, :, channel] = (
                target[channel] * brightness
            )

        # Blend only inside detected clothing mask
        alpha = mask_array.astype(np.float32) / 255.0
        alpha = np.clip(alpha, 0, 1)[:, :, None]

        result = (
            image_array * (1 - alpha)
            + recoloured * alpha
        )

        result = np.clip(result, 0, 255).astype("uint8")

        os.makedirs(
            os.path.dirname(output_path) or ".",
            exist_ok=True
        )

        Image.fromarray(result).save(output_path)

        return output_path

    except Exception as error:
        print("Colour transformation error:", error)
        raise
