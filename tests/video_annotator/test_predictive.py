from video_annotator.intelligence.predictive import predict_next_steps


def test_predict_next_steps_respects_upcoming_step_start():
    task_structure = {
        "steps": [
            {
                "step_id": 1,
                "name": "Prep",
                "start_frame": 0,
                "end_frame": 100,
                "confidence": 0.9
            },
            {
                "step_id": 2,
                "name": "Cook",
                "start_frame": 200,
                "end_frame": 300,
                "confidence": 0.8
            }
        ]
    }

    hints = predict_next_steps(task_structure, fps=30.0, lead_time_seconds=2.0)
    assert len(hints) == 1
    hint = hints[0]

    # Lead time = 60 frames; trigger should clamp to >= current end (100)
    assert hint.trigger_frame == 140
    assert hint.action_frame == 200
    assert hint.step_id == 2
