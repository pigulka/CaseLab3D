"""R2.4 Safety-Net: kontrakt staging / publish / cleanup w AsyncExporter.

Test zamraza obecny cykl życia pliku eksportowego w
``caselab_core.async_exporter.AsyncExporter._execute()``.

Zakres:
- wynik procesu trafia najpierw do pliku stagingowego w katalogu targetu,
- argument ``-o`` jest przepisywany z targetu na staging,
- target jest publikowany atomowo przez ``os.replace`` dopiero po sukcesie,
- po błędzie, timeoutie i anulowaniu staging jest usuwany,
- istniejący poprawny target nie jest nadpisywany przy nieudanym eksporcie.

Test używa TemporaryDirectory. Nie uruchamia OpenSCAD ani żadnego procesu
zewnętrznego i nie zmienia kodu produkcyjnego.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any, Callable
from unittest.mock import patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from caselab_core.async_exporter import (
    AsyncExporter,
    AsyncExportJob,
    AsyncExportResult,
)


class DeterministicEventLoop:
    """Minimalny adapter event loop bez Tkintera."""

    def __init__(self) -> None:
        self.scheduled: list[tuple[int, Callable[[], None]]] = []

    def call_later(
        self,
        delay_ms: int,
        callback: Callable[[], None],
    ) -> str:
        self.scheduled.append((int(delay_ms), callback))
        return f"scheduled-{len(self.scheduled)}"


class AsyncExporterStagingContractTests(unittest.TestCase):
    """R2.4 — Safety-Net atomowego staging/publish/cleanup."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

        self.root = Path(self.tmp.name)
        self.event_loop = DeterministicEventLoop()
        self.exporter = AsyncExporter(self.event_loop)
        self.addCleanup(self._close_exporter)

    def _close_exporter(self) -> None:
        self.exporter.shutdown()
        self.exporter.worker.join(timeout=2.0)
        self.assertFalse(
            self.exporter.worker.is_alive(),
            "Worker AsyncExporter nie zakończył się po shutdown().",
        )

    def _job(
        self,
        *,
        target: Path,
        command_count: int = 1,
    ) -> AsyncExportJob:
        commands = [
            [
                "openscad",
                "--export-format",
                "binstl",
                "-o",
                str(target),
                f"input_{index}.scad",
            ]
            for index in range(1, command_count + 1)
        ]

        return AsyncExportJob(
            kind="stl",
            commands=commands,
            output_path=target,
            timeout=30.0,
            callback=lambda _result: None,
            metadata={"test": "R2.4"},
        )

    @staticmethod
    def _result_for(
        job: AsyncExportJob,
        *,
        success: bool,
        cancelled: bool = False,
        returncode: int | None = None,
        error: str = "",
    ) -> AsyncExportResult:
        return AsyncExportResult(
            job_id=job.job_id,
            kind=job.kind,
            output_path=job.output_path,
            success=success,
            cancelled=cancelled,
            returncode=returncode,
            error=error,
            elapsed_s=0.01,
            command_index=1,
            metadata=dict(job.metadata),
        )

    def _assert_stage_shape(
        self,
        stage: Path,
        target: Path,
    ) -> None:
        self.assertNotEqual(stage, target)
        self.assertEqual(stage.parent, target.parent)
        self.assertEqual(stage.suffix, target.suffix)
        self.assertTrue(
            stage.name.startswith(f".{target.stem}."),
            f"Nieoczekiwana nazwa stagingu: {stage.name}",
        )

    def _assert_all_output_args_use_stage(
        self,
        staged_job: AsyncExportJob,
        target: Path,
    ) -> Path:
        self.assertNotEqual(staged_job.output_path, target)
        stage = Path(staged_job.output_path)
        self._assert_stage_shape(stage, target)

        for command in staged_job.commands:
            self.assertIn("-o", command)
            output_index = command.index("-o") + 1
            self.assertEqual(
                Path(command[output_index]),
                stage,
                "Każde polecenie eksportu musi wskazywać staging, nie target.",
            )
            self.assertNotEqual(
                Path(command[output_index]),
                target,
            )

        return stage

    def test_success_writes_stage_then_atomically_publishes_target(self) -> None:
        """Target pojawia się dopiero po sukcesie i atomowym os.replace()."""
        target = self.root / "model.stl"
        job = self._job(target=target, command_count=2)

        stage_seen: list[Path] = []
        publish_observations: list[tuple[Path, Path, bool, bool]] = []

        def fake_execute_staged(
            staged_job: AsyncExportJob,
        ) -> AsyncExportResult:
            stage = self._assert_all_output_args_use_stage(
                staged_job,
                target,
            )
            stage_seen.append(stage)

            # Najważniejsza granica publish:
            # przed zakończeniem renderu pliku docelowego jeszcze nie ma.
            self.assertFalse(target.exists())
            self.assertTrue(stage.exists())

            stage.write_bytes(b"VALID-STAGED-STL")
            self.assertFalse(target.exists())

            return self._result_for(
                staged_job,
                success=True,
                returncode=0,
            )

        real_replace = os.replace

        def observing_replace(
            src: os.PathLike[str] | str,
            dst: os.PathLike[str] | str,
        ) -> None:
            src_path = Path(src)
            dst_path = Path(dst)

            publish_observations.append(
                (
                    src_path,
                    dst_path,
                    src_path.exists(),
                    dst_path.exists(),
                )
            )

            self.assertTrue(src_path.exists())
            self.assertFalse(
                dst_path.exists(),
                "Nowy target nie powinien istnieć przed pierwszą publikacją.",
            )
            real_replace(src_path, dst_path)

        with (
            patch.object(
                self.exporter,
                "_execute_staged",
                side_effect=fake_execute_staged,
            ),
            patch(
                "caselab_core.export_port.os.replace",
                side_effect=observing_replace,
            ) as replace_mock,
        ):
            result = self.exporter._execute(job)

        self.assertTrue(result.success)
        self.assertFalse(result.cancelled)
        self.assertEqual(result.output_path, target)

        self.assertEqual(len(stage_seen), 1)
        stage = stage_seen[0]

        replace_mock.assert_called_once()
        self.assertEqual(len(publish_observations), 1)

        src, dst, src_existed, dst_existed = publish_observations[0]
        self.assertEqual(src, stage)
        self.assertEqual(dst, target)
        self.assertTrue(src_existed)
        self.assertFalse(dst_existed)

        self.assertTrue(target.exists())
        self.assertEqual(target.read_bytes(), b"VALID-STAGED-STL")

        # finally: stage.unlink(missing_ok=True)
        self.assertFalse(
            stage.exists(),
            "Plik stagingowy musi zniknąć po udanej publikacji.",
        )

    def test_failed_process_cleans_stage_and_preserves_existing_target(self) -> None:
        """Błąd procesu nie publikuje stagingu ani nie niszczy starego targetu."""
        target = self.root / "existing.stl"
        target.write_bytes(b"KNOWN-GOOD-OLD-STL")
        job = self._job(target=target)

        stage_seen: list[Path] = []

        def fake_execute_staged(
            staged_job: AsyncExportJob,
        ) -> AsyncExportResult:
            stage = self._assert_all_output_args_use_stage(
                staged_job,
                target,
            )
            stage_seen.append(stage)

            self.assertEqual(
                target.read_bytes(),
                b"KNOWN-GOOD-OLD-STL",
            )

            # Symulujemy uszkodzony/niepełny output procesu.
            stage.write_bytes(b"BROKEN-PARTIAL-STL")

            return self._result_for(
                staged_job,
                success=False,
                returncode=1,
                error="synthetic render failure",
            )

        with (
            patch.object(
                self.exporter,
                "_execute_staged",
                side_effect=fake_execute_staged,
            ),
            patch(
                "caselab_core.export_port.os.replace",
            ) as replace_mock,
        ):
            result = self.exporter._execute(job)

        self.assertFalse(result.success)
        self.assertFalse(result.cancelled)
        self.assertEqual(result.output_path, target)
        self.assertEqual(result.error, "synthetic render failure")

        replace_mock.assert_not_called()

        self.assertEqual(len(stage_seen), 1)
        self.assertFalse(stage_seen[0].exists())
        self.assertTrue(target.exists())
        self.assertEqual(
            target.read_bytes(),
            b"KNOWN-GOOD-OLD-STL",
            "Nieudany eksport nie może nadpisać poprzedniego poprawnego STL.",
        )

    def test_timeout_result_cleans_stage_and_does_not_publish(self) -> None:
        """Timeout pozostawia target nietknięty i usuwa częściowy staging."""
        target = self.root / "timeout_target.stl"
        target.write_bytes(b"OLD-TIMEOUT-TARGET")
        job = self._job(target=target)

        stage_seen: list[Path] = []

        def fake_execute_staged(
            staged_job: AsyncExportJob,
        ) -> AsyncExportResult:
            stage = self._assert_all_output_args_use_stage(
                staged_job,
                target,
            )
            stage_seen.append(stage)
            stage.write_bytes(b"PARTIAL-TIMEOUT-DATA")

            return self._result_for(
                staged_job,
                success=False,
                error="Przekroczono limit czasu 30 s.",
            )

        with (
            patch.object(
                self.exporter,
                "_execute_staged",
                side_effect=fake_execute_staged,
            ),
            patch(
                "caselab_core.export_port.os.replace",
            ) as replace_mock,
        ):
            result = self.exporter._execute(job)

        self.assertFalse(result.success)
        self.assertFalse(result.cancelled)
        self.assertIn("Przekroczono limit czasu", result.error)

        replace_mock.assert_not_called()

        self.assertEqual(len(stage_seen), 1)
        self.assertFalse(stage_seen[0].exists())
        self.assertEqual(
            target.read_bytes(),
            b"OLD-TIMEOUT-TARGET",
        )

    def test_cancellation_after_successful_render_prevents_publish_and_cleans_stage(
        self,
    ) -> None:
        """Cancel ustawiony przed publish blokuje os.replace i usuwa staging."""
        target = self.root / "cancel_target.stl"
        target.write_bytes(b"OLD-CANCEL-TARGET")
        job = self._job(target=target)

        stage_seen: list[Path] = []

        def fake_execute_staged(
            staged_job: AsyncExportJob,
        ) -> AsyncExportResult:
            stage = self._assert_all_output_args_use_stage(
                staged_job,
                target,
            )
            stage_seen.append(stage)
            stage.write_bytes(b"NEW-BUT-CANCELLED-STL")

            # Najostrzejszy przypadek: proces już zakończył się sukcesem,
            # ale cancel pojawia się przed sekcją publikacji.
            self.exporter._cancel_event.set()

            return self._result_for(
                staged_job,
                success=True,
                returncode=0,
            )

        with (
            patch.object(
                self.exporter,
                "_execute_staged",
                side_effect=fake_execute_staged,
            ),
            patch(
                "caselab_core.export_port.os.replace",
            ) as replace_mock,
            patch(
                "caselab_core.async_exporter.time.monotonic",
                return_value=time.monotonic(),
            ),
        ):
            result = self.exporter._execute(job)

        self.assertFalse(result.success)
        self.assertTrue(result.cancelled)
        self.assertEqual(
            result.error,
            "Eksport anulowany przez użytkownika.",
        )
        self.assertEqual(result.output_path, target)

        replace_mock.assert_not_called()

        self.assertEqual(len(stage_seen), 1)
        self.assertFalse(stage_seen[0].exists())
        self.assertEqual(
            target.read_bytes(),
            b"OLD-CANCEL-TARGET",
            "Anulowany eksport nie może opublikować nowego pliku.",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
