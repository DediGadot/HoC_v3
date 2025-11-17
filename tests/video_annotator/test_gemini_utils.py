import numpy as np

from video_annotator.models.gemini_client import GeminiClient


def test_frame_to_pil_image_converts_bgr_to_rgb():
    # Create a BGR pixel (blue channel high)
    frame = np.zeros((1, 1, 3), dtype=np.uint8)
    frame[0, 0] = [255, 0, 0]  # BGR = blue

    pil_image = GeminiClient._frame_to_pil_image(frame)
    rgb_pixel = pil_image.getpixel((0, 0))

    # After conversion the red channel should carry the blue value
    assert rgb_pixel == (0, 0, 255)
