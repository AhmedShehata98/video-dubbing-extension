"""Which step each running job is on, for clients that poll while they wait.

Kept in memory, so it assumes a single server process.
"""

from .models import PipelineStep

_current: dict[str, PipelineStep] = {}


def set_step(job_id: str, step: PipelineStep) -> None:
    _current[job_id] = step


def get_step(job_id: str) -> PipelineStep | None:
    return _current.get(job_id)


def forget(job_id: str) -> None:
    _current.pop(job_id, None)
