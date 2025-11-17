from video_annotator.pipeline.stage3_understanding import VisualUnderstandingPipeline


def test_object_mapping_overlap_includes_partial_ranges():
    """Object mappings that overlap a step at either edge should be included."""
    overlap_cases = [
        ([90, 110], True),   # fully inside
        ([50, 95], True),    # ends inside
        ([190, 250], True),  # starts inside
        ([0, 50], False),    # entirely before
        ([250, 400], False)  # entirely after
    ]

    for frame_range, expected in overlap_cases:
        assert (
            VisualUnderstandingPipeline._object_mapping_overlaps_step(100, 200, frame_range)
            == expected
        )
