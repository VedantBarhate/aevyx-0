import time

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest


def test_playground_runs_real_inference_and_renders_inspector():
    app = AppTest.from_file("playground/app.py", default_timeout=20).run()
    assert not app.exception
    assert app.title[0].value == "AEVYX Playground"
    app.text_area[0].set_value("")
    app.number_input[0].set_value(2)
    next(button for button in app.button if button.label == "Generate").click()
    app.run()
    for _ in range(30):
        if app.code and app.code[0].value == "th":
            break
        time.sleep(0.1)
        app.run()
    assert not app.exception
    assert app.code[0].value == "th"
    for page in ("Computation Inspector", "Model Architecture", "Benchmarks", "Research Status"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page


def test_previous_run_is_labeled_and_can_be_cleared():
    app = AppTest.from_file("playground/app.py", default_timeout=20).run()
    from playground.inference import run
    app.session_state.result = run("plaintext", "", 1)
    app.run()
    assert any("Previous run" in item.value for item in app.info)
    app.text_area[0].set_value("a").run()
    next(button for button in app.button if button.label == "Clear").click().run()
    assert "result" not in app.session_state
    assert app.text_area[0].value == "the cat"


def test_busy_playground_refuses_a_second_submission(monkeypatch):
    from threading import Event

    from playground import inference

    started = Event()
    release = Event()
    calls = []

    def slow(*args, **kwargs):
        calls.append(args)
        started.set()
        assert release.wait(20)
        raise InterruptedError

    monkeypatch.setattr(inference, "run", slow)
    first = AppTest.from_file("playground/app.py", default_timeout=20).run()
    second = AppTest.from_file("playground/app.py", default_timeout=20).run()
    try:
        next(button for button in first.button if button.label == "Generate").click().run()
        assert started.wait(5)
        first.run()
        assert next(button for button in first.button if button.label == "Generate").disabled
        next(button for button in second.button if button.label == "Generate").click().run()
        assert any("Another Playground run is active" in item.value for item in second.info)
        assert len(calls) == 1
    finally:
        release.set()
