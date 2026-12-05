"""Request models (validated) and response models (OpenAPI documentation only; handlers build dicts)."""

from __future__ import annotations

from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

DataType = TypeVar("DataType")
RunKind = Literal["generate", "validate", "mutate", "run-all"]
RunStatusName = Literal["queued", "running", "succeeded", "failed", "cancelled"]
FileKind = Literal["solution-patch", "feature-tests", "task-toml", "dockerfile", "instruction"]


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RunKind
    count: int | None = Field(default=None, ge=1, le=20, description="generate / run-all: tasks to generate")
    mode: Literal["auto", "llm", "blueprint"] | None = Field(default=None, description="generate / run-all")
    repeat: int | None = Field(default=None, ge=1, le=5, description="validate / run-all: trials per agent")


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any | None = None


class Envelope(BaseModel, Generic[DataType]):
    data: DataType | None
    meta: dict[str, Any]
    error: ErrorBody | None


class LatestValidation(BaseModel):
    nopRewards: list[float | None]
    oracleRewards: list[float | None]
    lintPassed: bool
    executionMode: str | None
    validatedAt: str | None


class TaskSummary(BaseModel):
    slug: str
    title: str
    category: str | None
    difficulty: str | None
    generatorMode: str | None
    baseCommit: str | None
    releaseTag: str | None
    createdAt: str
    failToPassCount: int
    passToPassCount: int
    latestValidation: LatestValidation | None
    mutationKillRate: float | None


class TaskDetail(TaskSummary):
    description: str | None
    instructionMarkdown: str
    taskToml: dict[str, Any]
    failToPass: list[str]
    passToPass: list[str] = Field(description="First 50 pass-to-pass node ids; see passToPassCount")
    passToPassSampleSize: int
    featureTestFiles: list[str]


class RunProgress(BaseModel):
    completedSteps: int
    totalSteps: int
    currentStep: str | None


class RunSummary(BaseModel):
    runId: str
    kind: RunKind
    status: RunStatusName
    parameters: dict[str, Any]
    createdAt: str
    startedAt: str | None
    finishedAt: str | None
    durationMs: int | None
    progress: RunProgress
    resultSummary: dict[str, Any] | None


class RunDetail(RunSummary):
    queuePosition: int | None
    lastEventId: int | None
    eventsUrl: str


class HealthStatus(BaseModel):
    status: Literal["ok", "shutting-down"]
    version: str
    dockerAvailable: bool
    dockerCheckedAt: str | None
    queueDepth: int
    activeRuns: int
    maximumQueueLength: int
    workerConcurrency: int
    activeEventStreams: int
    peakEventStreams: int
    pipelineMode: Literal["real", "fake", "custom"]
    uptimeSeconds: float


class EvidenceSummary(BaseModel):
    totalTasks: int
    distinctCategories: list[str]
    distinctCategoryCount: int
    allNopZero: bool
    allOracleOne: bool
    allLintPassed: bool
    mutationKillRate: float | None
    mutantsKilled: int | None
    mutantsTotal: int | None
    lastValidatedAt: str | None
    executionMode: str | None
    repeatTrials: int | None
    baseCommit: str | None
    foundationRepository: str | None
    catalogTaskCount: int
