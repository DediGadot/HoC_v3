import numpy as np

from video_annotator.overlays.arrows import ArrowGenerator


def test_arrow_generator_honors_custom_color():
    generator = ArrowGenerator()
    img = generator.generate_static_arrow(
        start_pos=(10, 10),
        end_pos=(50, 10),
        image_size=(100, 100),
        color="#00FF00"
    )
    # Ensure start pixel uses provided color (0,255,0) with alpha 255
    pixel = img[10, 10]
    np.testing.assert_array_equal(pixel.tolist(), [0, 255, 0, 255])
