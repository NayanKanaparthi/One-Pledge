"""The named failures of the harness. Each carries a code and one sentence that says what is wrong
and what to run; the command line prints the sentence and exits 1 (SPEC 2.3, 20.2)."""

from __future__ import annotations


class EvaluationError(Exception):
    """A failure the operator can act on: a fixed code and one plain sentence, never a value."""

    code = "EVALUATION_FAILED"

    def __init__(self, sentence: str) -> None:
        super().__init__(sentence)
        self.sentence = sentence


class ConfigurationError(EvaluationError):
    """The `.env` file is missing, unreadable or holds a value of the wrong form."""

    code = "CONFIGURATION_ERROR"


class PostgresUnreachableError(EvaluationError):
    """PostgreSQL does not answer at `PG_ADMIN_URL`, or refuses the superuser."""

    code = "POSTGRES_UNREACHABLE"


class PortInUseError(EvaluationError):
    """A port of the stack is taken by a program that is not the stack's service."""

    code = "PORT_IN_USE"


class ServiceStartError(EvaluationError):
    """A service did not become healthy in time."""

    code = "SERVICE_DID_NOT_START"


class CommandFailedError(EvaluationError):
    """A program of the stack ran and reported a failure."""

    code = "COMMAND_FAILED"


class StackNotRunningError(EvaluationError):
    """A command needs a service of the stack that is not running."""

    code = "STACK_NOT_RUNNING"


class StackRunningError(EvaluationError):
    """A command would change the databases under a running stack."""

    code = "STACK_RUNNING"


class DataSetError(EvaluationError):
    """A data set file is missing, unreadable or outside its bounds."""

    code = "DATA_SET_INVALID"


class ServiceAnswerError(EvaluationError):
    """A service of the stack answered outside what the harness can use."""

    code = "SERVICE_ANSWER_INVALID"


class ReplayFailedError(EvaluationError):
    """A tape of the replay ended FAILED or did not finish in time."""

    code = "REPLAY_FAILED"
