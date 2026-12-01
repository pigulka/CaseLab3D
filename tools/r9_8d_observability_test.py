from __future__ import annotations

import traceback

from caselab_core.event_bus import EventBus
from caselab_ui.preview.preview_orchestrator import PreviewOrchestrator


class _Canvas:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def delete(self, *_args, **_kwargs):
        return None

    def create_text(self, *_args, **kwargs):
        self.messages.append(str(kwargs.get("text", "")))
        return len(self.messages)




class _ExplodingPipelineOrchestrator(PreviewOrchestrator):
    def _render_impl(self) -> None:
        raise RuntimeError("synthetic deep render failure")


class _FailingPreviewApp:
    """Minimalny host, który symuluje nieoczekiwany błąd renderera."""

    def __init__(self) -> None:
        self.preview_canvas = _Canvas()
        self.preview_hitboxes = []
        self._preview_image_refs = []
        self.logged: list[dict[str, str]] = []

    def read_params(self):
        raise RuntimeError("synthetic preview failure")

    def log_exception(self, context, exc):
        # Produkcyjny CaseLab technical_log() robi analogiczne format_exception.
        self.logged.append(
            {
                "context": str(context),
                "error": repr(exc),
                "traceback": "".join(
                    traceback.format_exception(type(exc), exc, exc.__traceback__)
                ),
            }
        )


def test_event_bus_error_contains_callback_traceback_and_event_name() -> None:
    bus = EventBus()
    delivered: list[int] = []

    def broken_subscriber(event) -> None:
        raise RuntimeError(f"subscriber exploded at sequence {event.sequence}")

    def healthy_subscriber(event) -> None:
        delivered.append(event.sequence)

    bus.subscribe("project.model.changed", broken_subscriber, weak=False)
    bus.subscribe("project.model.changed", healthy_subscriber, weak=False)

    # Awaria pierwszego subskrybenta nie może przerwać publish() ani dostarczenia
    # tego samego zdarzenia do kolejnego odbiorcy.
    event = bus.publish(
        "project.model.changed",
        {"revision_after": 17},
        source="R9.8D-test",
    )

    assert delivered == [event.sequence]

    stats = bus.stats()
    assert stats["error_count"] == 1
    assert stats["delivered"] == 1

    error = stats["errors"][0]

    # Pola kompatybilne ze starszym EventBus pozostają dostępne.
    assert error["sequence"] == event.sequence
    assert error["topic"] == "project.model.changed"
    assert "RuntimeError" in error["error"]
    assert error["duration_ms"] >= 0.0

    # R9.8D — rozszerzona obserwowalność.
    assert error["event_name"] == "project.model.changed"
    assert error["source"] == "R9.8D-test"
    assert "broken_subscriber" in error["callback"]
    assert "Traceback (most recent call last)" in error["traceback"]
    assert "broken_subscriber" in error["traceback"]
    assert "subscriber exploded" in error["traceback"]


def test_preview_render_exception_is_logged_and_isolated() -> None:
    app = _FailingPreviewApp()
    orchestrator = PreviewOrchestrator(app)

    # render() nie może propagować sporadycznego błędu do pętli Tk.
    orchestrator.render()

    assert len(app.logged) == 1
    entry = app.logged[0]

    assert "PreviewOrchestrator.render" in entry["context"]
    assert "read_params" in entry["context"]
    assert "RuntimeError" in entry["error"]
    assert "Traceback (most recent call last)" in entry["traceback"]
    assert "synthetic preview failure" in entry["traceback"]

    assert app._last_preview_error == "synthetic preview failure"
    assert any("Podgląd chwilowo wstrzymany" in text for text in app.preview_canvas.messages)
    assert any("szczegóły zapisano w logu" in text for text in app.preview_canvas.messages)


def test_preview_render_pipeline_error_is_caught_by_outer_boundary() -> None:
    app = _FailingPreviewApp()
    orchestrator = _ExplodingPipelineOrchestrator(app)

    orchestrator.render()

    assert len(app.logged) == 1
    entry = app.logged[0]
    assert "render_pipeline" in entry["context"]
    assert "synthetic deep render failure" in entry["traceback"]
    assert app._last_preview_error == "synthetic deep render failure"
