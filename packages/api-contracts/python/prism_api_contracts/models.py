from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class ReleaseChannel(str, Enum):
    LEGACY = "legacy"
    SHADOW = "shadow"
    ENABLED = "enabled"


class MigrationState(ContractModel):
    workflow: str = Field(min_length=1, max_length=100)
    channel: ReleaseChannel
    parity_required: bool = True
    legacy_reference: str = Field(min_length=1)


class HealthResponse(ContractModel):
    status: str = "ok"
    contract_version: str = "v1"
    generated_at: datetime
    migrations: tuple[MigrationState, ...]


class ProviderReadiness(ContractModel):
    """Diagnostic state for an optional provider or required persistence boundary.

    AI configuration remains non-blocking. Durable analytical history is reported
    separately because a production history-enabled deployment must not silently
    accept work when its evidence store is unavailable.
    """

    name: str = Field(min_length=1)
    status: Literal["configured", "not_configured", "ready", "unavailable"]
    detail: str = Field(min_length=1)


class ReadinessResponse(ContractModel):
    status: Literal["ready"] = "ready"
    contract_version: str = "v1"
    generated_at: datetime
    providers: tuple[ProviderReadiness, ...]


class ApiError(ContractModel):
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    request_id: Optional[str] = None


class OverviewDataset(ContractModel):
    dataset_id: str = Field(min_length=1)
    revision: int = Field(ge=0)
    source_name: str = Field(min_length=1)
    source_fingerprint: str = Field(min_length=16)
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)


class OverviewProvenance(ContractModel):
    source_fingerprint: str = Field(min_length=16)
    dataset_revision: int = Field(ge=0)
    parameters: dict[str, object] = Field(default_factory=dict)
    service_version: str = Field(min_length=1)
    computed_at: datetime


class OutlierFinding(ContractModel):
    count: int = Field(ge=0)
    pct: float = Field(ge=0, le=100)


class OverviewQuality(ContractModel):
    n_rows: int = Field(ge=0)
    n_cols: int = Field(ge=0)
    missing_by_column: dict[str, float]
    total_missing_cells: int = Field(ge=0)
    total_missing_pct: float = Field(ge=0, le=100)
    duplicate_rows: int = Field(ge=0)
    memory_usage: str
    outliers: dict[str, OutlierFinding]
    all_null_columns: list[str]


class OverviewHealth(ContractModel):
    completeness: int = Field(ge=0, le=30)
    consistency: int = Field(ge=0, le=25)
    uniqueness: int = Field(ge=0, le=15)
    validity: int = Field(ge=0, le=15)
    outlier_burden: int = Field(ge=0, le=15)
    total: int = Field(ge=0, le=100)


class DistributionBucket(ContractModel):
    label: Optional[Any]
    count: int = Field(ge=0)


class NumericSummary(ContractModel):
    min: Optional[Union[float, int, str]] = None
    max: Optional[Union[float, int, str]] = None
    mean: Optional[float] = None
    median: Optional[float] = None
    skewness: Optional[str] = None
    kurtosis: Optional[str] = None


class OverviewColumn(ContractModel):
    name: str = Field(min_length=1)
    semantic_type: Literal["numeric", "datetime", "categorical", "text", "all_null"]
    missing_pct: float = Field(ge=0, le=100)
    unique_count: int = Field(ge=0)
    health: Literal["good", "warning", "issue"]
    issues: list[str]
    warnings: list[str]
    distribution: list[DistributionBucket]
    numeric: Optional[NumericSummary] = None


class CorrelationFinding(ContractModel):
    left: str = Field(min_length=1)
    right: str = Field(min_length=1)
    coefficient: float = Field(ge=-1, le=1)


class OverviewSuggestion(ContractModel):
    workflow: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class OverviewProfileResponse(ContractModel):
    dataset: OverviewDataset
    provenance: OverviewProvenance
    quality: OverviewQuality
    health: OverviewHealth
    columns: list[OverviewColumn]
    correlations: list[CorrelationFinding]
    suggestions: list[OverviewSuggestion]


class DatasetRowsResponse(ContractModel):
    dataset: OverviewDataset
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    total_rows: int = Field(ge=0)
    rows: list[dict[str, Optional[Any]]]
    provenance: OverviewProvenance


class AtlasOverviewAction(str, Enum):
    EXPLAIN_DATASET = "explain_dataset"
    DIAGNOSE_QUALITY = "diagnose_quality"
    INSPECT_ANOMALY = "inspect_anomaly"
    SUGGEST_NEXT_ANALYSIS = "suggest_next_analysis"
    TRACE_SOURCE = "trace_source"
    COMPARE_COLUMNS = "compare_columns"
    SUMMARIZE_RISKS = "summarize_risks"


class AtlasOverviewRequest(ContractModel):
    action: AtlasOverviewAction
    column: Optional[str] = None
    comparison_column: Optional[str] = None


class AtlasEvidence(ContractModel):
    label: str = Field(min_length=1)
    value: str = Field(min_length=1)


class AtlasOverviewResponse(ContractModel):
    action: AtlasOverviewAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]
    provenance: OverviewProvenance


class SqlSourceType(str, Enum):
    LOCAL_DATASET = "local_dataset"
    MYSQL = "mysql"
    POSTGRESQL = "postgresql"
    SQLSERVER = "sqlserver"
    SQLITE = "sqlite"


class SqlDialect(str, Enum):
    DUCKDB = "duckdb"
    MYSQL = "mysql"
    POSTGRESQL = "postgresql"
    SQLSERVER = "sqlserver"
    SQLITE = "sqlite"


class QueryExecutionState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class QueryRisk(str, Enum):
    SAFE_READ = "safe_read"
    GOVERNED_WRITE = "governed_write"
    UNKNOWN = "unknown"


class SqlCapability(ContractModel):
    name: str = Field(min_length=1)
    supported: bool
    reason: Optional[str] = None


class SqlConnectionSummary(ContractModel):
    connection_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    source_type: SqlSourceType
    dialect: SqlDialect
    status: Literal["ready", "degraded", "unavailable"]
    capabilities: list[SqlCapability]
    source_fingerprint: Optional[str] = None


class SqlColumn(ContractModel):
    name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)
    nullable: bool
    sample_count: int = Field(ge=0)


class SqlTable(ContractModel):
    name: str = Field(min_length=1)
    columns: list[SqlColumn]


class SqlSchemaResponse(ContractModel):
    connection: SqlConnectionSummary
    tables: list[SqlTable]
    schema_fingerprint: str = Field(min_length=16)
    warnings: list[str] = Field(default_factory=list)


class SqlRunRequest(ContractModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1, max_length=250_000)
    parameters: dict[str, Any] = Field(default_factory=dict)
    timeout_ms: int = Field(default=30_000, ge=100, le=120_000)
    result_limit: int = Field(default=1_000, ge=1, le=10_000)
    client_request_id: Optional[str] = Field(default=None, min_length=8, max_length=128)


class SqlResultColumn(ContractModel):
    name: str = Field(min_length=1)
    data_type: str = Field(min_length=1)


class SqlProvenance(ContractModel):
    connection_id: str = Field(min_length=1)
    source_fingerprint: str = Field(min_length=16)
    schema_fingerprint: str = Field(min_length=16)
    sql_fingerprint: str = Field(min_length=16)
    sql_version: int = Field(default=1, ge=1)
    dialect: SqlDialect
    parameters: dict[str, Any] = Field(default_factory=dict)
    service_version: str = Field(min_length=1)
    executed_at: datetime
    result_fingerprint: Optional[str] = None
    downstream_objects: list[str] = Field(default_factory=list)


class SqlRunResponse(ContractModel):
    run_id: str = Field(min_length=1)
    state: QueryExecutionState
    risk: QueryRisk
    sql: str
    result_columns: list[SqlResultColumn] = Field(default_factory=list)
    row_count: int = Field(default=0, ge=0)
    returned_row_count: int = Field(default=0, ge=0)
    truncated: bool = False
    duration_ms: Optional[int] = Field(default=None, ge=0)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    provenance: SqlProvenance


class SqlResultPageResponse(ContractModel):
    run: SqlRunResponse
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=1_000)
    rows: list[dict[str, Optional[Any]]]


class SqlResultPromotionResponse(ContractModel):
    run: SqlRunResponse
    dataset: OverviewDataset


class SqlPlanResponse(ContractModel):
    connection_id: str = Field(min_length=1)
    supported: bool
    plan: list[str] = Field(default_factory=list)
    warning: Optional[str] = None


class SqlSnippet(ContractModel):
    snippet_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=120)
    sql: str = Field(min_length=1, max_length=250_000)
    dialect: SqlDialect
    parameters: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SqlSnippetCreate(ContractModel):
    name: str = Field(min_length=1, max_length=120)
    sql: str = Field(min_length=1, max_length=250_000)
    dialect: SqlDialect
    parameters: dict[str, Any] = Field(default_factory=dict)


class JoinDiagnosticsRequest(ContractModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1, max_length=250_000)


class JoinKeyCardinality(ContractModel):
    table: str
    column: str
    total_rows: int = Field(ge=0)
    distinct_keys: int = Field(ge=0)
    null_keys: int = Field(ge=0)
    duplicate_key_rows: int = Field(ge=0)


class JoinDiagnostic(ContractModel):
    join_index: int = Field(ge=0)
    join_kind: str
    left: JoinKeyCardinality
    right: JoinKeyCardinality
    unmatched_left_rows: int = Field(ge=0)
    unmatched_right_rows: int = Field(ge=0)
    row_multiplication_risk: bool


class JoinDiagnosticsResponse(ContractModel):
    connection_id: str
    sql_fingerprint: str
    joins: list[JoinDiagnostic] = Field(default_factory=list)
    unsupported_notes: list[str] = Field(default_factory=list)


class CteListRequest(ContractModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1, max_length=250_000)


class CteListResponse(ContractModel):
    ctes: list[str] = Field(default_factory=list)


class CteMaterializeRequest(ContractModel):
    connection_id: str = Field(min_length=1)
    sql: str = Field(min_length=1, max_length=250_000)
    cte_name: str = Field(min_length=1)


class CteMaterializeResponse(ContractModel):
    cte_name: str
    materialized_sql: str


class ResultComparisonRequest(ContractModel):
    base_run_id: str = Field(min_length=1)
    compare_run_id: str = Field(min_length=1)
    key_columns: list[str] = Field(min_length=1)
    max_sample_diffs: int = Field(default=50, ge=1, le=500)


class ResultRowDiff(ContractModel):
    key: dict[str, Any]
    change: Literal["added", "removed", "changed"]
    changed_columns: list[str] = Field(default_factory=list)
    base_values: Optional[dict[str, Any]] = None
    compare_values: Optional[dict[str, Any]] = None


class ResultComparisonResponse(ContractModel):
    base_run_id: str
    compare_run_id: str
    key_columns: list[str]
    base_row_count: int = Field(ge=0)
    compare_row_count: int = Field(ge=0)
    duplicate_key_count_base: int = Field(ge=0)
    duplicate_key_count_compare: int = Field(ge=0)
    added_count: int = Field(ge=0)
    removed_count: int = Field(ge=0)
    changed_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)
    sample_diffs: list[ResultRowDiff] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AtlasSqlAction(str, Enum):
    EXPLAIN_QUERY = "explain_query"
    OPTIMIZE_QUERY = "optimize_query"
    DEBUG_ERROR = "debug_error"
    INSPECT_PLAN = "inspect_plan"
    GENERATE_SQL = "generate_sql"
    COMPARE_QUERIES = "compare_queries"
    EXPLAIN_SELECTION = "explain_selection"
    TRACE_LINEAGE = "trace_lineage"
    CONVERT_RESULT = "convert_result"


class AtlasSqlRequest(ContractModel):
    action: AtlasSqlAction
    connection_id: str = Field(min_length=1)
    sql: Optional[str] = Field(default=None, max_length=250_000)
    selected_text: Optional[str] = Field(default=None, max_length=50_000)
    intent: Optional[str] = Field(default=None, max_length=2_000)
    comparison_sql: Optional[str] = Field(default=None, max_length=250_000)


class AtlasSqlResponse(ContractModel):
    action: AtlasSqlAction
    summary: str = Field(min_length=1)
    draft_sql: Optional[str] = None
    evidence: list[AtlasEvidence]
    uncertainty: str = Field(min_length=1)
    executable: bool = False


class AiAnalystOutcome(str, Enum):
    ANSWERED = "answered"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    SQL_READY = "sql_ready"
    PROVIDER_FALLBACK = "provider_fallback"


class AiProviderStatus(str, Enum):
    DETERMINISTIC = "deterministic"
    OLLAMA = "ollama"
    FALLBACK = "fallback"


class AiAnalystRequest(ContractModel):
    question: str = Field(min_length=3, max_length=4_000)
    dataset_id: Optional[str] = Field(default=None, min_length=1)
    result_run_id: Optional[str] = Field(default=None, min_length=1)
    follow_up_to: Optional[str] = Field(default=None, min_length=1)


class AiEvidence(ContractModel):
    kind: Literal["dataset", "quality", "column", "correlation", "sql_result", "limitation"]
    label: str = Field(min_length=1, max_length=200)
    value: str = Field(min_length=1, max_length=1_000)
    provenance_ref: str = Field(min_length=1, max_length=200)


class AiContextPacket(ContractModel):
    dataset_id: str = Field(min_length=1)
    source_fingerprint: str = Field(min_length=16)
    column_count: int = Field(ge=0)
    row_count: int = Field(ge=0)
    raw_sample_rows: int = Field(ge=0, le=12)
    token_budget: int = Field(ge=1, le=8_000)
    prompt_version: str = Field(min_length=1)
    config_version: str = Field(min_length=1)
    result_run_id: Optional[str] = None


class AiAnalystResponse(ContractModel):
    request_id: str = Field(min_length=1)
    outcome: AiAnalystOutcome
    answer: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    limiting_factors: list[str] = Field(default_factory=list)
    recommended_next_step: str = Field(min_length=1)
    evidence: list[AiEvidence]
    context: AiContextPacket
    provider: AiProviderStatus
    sql_draft: Optional[str] = Field(default=None, max_length=250_000)
    sql_connection_id: Optional[str] = None
    provenance: dict[str, Any] = Field(default_factory=dict)


# --- Phase 6A: Clean ---------------------------------------------------------


class CleanIssueKind(str, Enum):
    MISSING_VALUES = "missing_values"
    DUPLICATE_ROWS = "duplicate_rows"
    ALL_NULL_COLUMN = "all_null_column"
    TYPE_MISMATCH = "type_mismatch"
    OUTLIER_BURDEN = "outlier_burden"


class CleanOperation(str, Enum):
    DROP_DUPLICATES = "drop_duplicates"
    FILL_MISSING = "fill_missing"
    DROP_MISSING_ROWS = "drop_missing_rows"
    CONVERT_TYPE = "convert_type"
    RENAME_COLUMN = "rename_column"
    DROP_COLUMN = "drop_column"
    TRIM_WHITESPACE = "trim_whitespace"
    NORMALIZE_CASE = "normalize_case"
    CATEGORY_MAPPING = "category_mapping"
    DEDUPLICATE_SURVIVORSHIP = "deduplicate_survivorship"
    EXTRACT_IDENTIFIER_COMPONENTS = "extract_identifier_components"
    EXTRACT_NUMERIC_UNIT = "extract_numeric_unit"
    SPLIT_DELIMITED = "split_delimited"


class FillStrategy(str, Enum):
    MEAN = "mean"
    MEDIAN = "median"
    MODE = "mode"
    CONSTANT = "constant"
    FORWARD_FILL = "forward_fill"


class CleanIssue(ContractModel):
    issue_id: str = Field(min_length=1)
    kind: CleanIssueKind
    column: Optional[str] = None
    severity: Literal["low", "medium", "high"]
    affected_rows: int = Field(ge=0)
    description: str = Field(min_length=1)
    suggested_operation: Optional[CleanOperation] = None


class CleanTransformationRequest(ContractModel):
    operation: CleanOperation
    column: Optional[str] = Field(default=None, min_length=1)
    new_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    target_type: Optional[Literal["numeric", "text", "datetime", "boolean"]] = None
    fill_strategy: Optional[FillStrategy] = None
    fill_value: Optional[str] = None
    case: Optional[Literal["lower", "upper", "title"]] = None
    category_mapping: Optional[dict[str, str]] = None
    case_sensitive: Optional[bool] = None
    preserve_unmatched: Optional[bool] = None
    group_by_columns: Optional[list[str]] = None
    survivorship_rule: Optional[Literal["first", "last", "most_complete", "max_by_column"]] = None
    survivorship_tiebreak_column: Optional[str] = None
    date_format: Optional[str] = Field(default=None, min_length=1, max_length=64)
    number_locale: Optional[Literal["standard", "european"]] = None
    family_signature: Optional[str] = Field(default=None, min_length=1, max_length=200)
    delimiter: Optional[str] = Field(default=None, min_length=1, max_length=8)
    max_parts: Optional[int] = Field(default=None, ge=2, le=20)
    output_columns: Optional[list[str]] = Field(default=None, min_length=1, max_length=20)
    review_token: Optional[str] = None


class CleanTransformation(ContractModel):
    transformation_id: str = Field(min_length=1)
    operation: CleanOperation
    column: Optional[str] = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    affected_rows: int = Field(ge=0)
    affected_columns: list[str] = Field(default_factory=list)
    source_revision: int = Field(ge=0)
    resulting_revision: int = Field(ge=0)
    source_fingerprint: str = Field(min_length=16)
    resulting_fingerprint: str = Field(min_length=16)
    reversible: bool = True
    created_at: datetime


class CleanRowInspection(ContractModel):
    source_row: str
    status: Literal["changed", "removed", "unresolved", "newly_missing"]
    before: dict[str, Optional[Any]]
    after: Optional[dict[str, Optional[Any]]] = None


class CleanPreviewResponse(ContractModel):
    operation: CleanOperation
    affected_rows: int = Field(ge=0)
    affected_columns: list[str] = Field(default_factory=list)
    before_sample: list[dict[str, Optional[Any]]]
    after_sample: list[dict[str, Optional[Any]]]
    warnings: list[str] = Field(default_factory=list)
    projected_health: OverviewHealth
    unresolved_values: list[str] = Field(default_factory=list)
    review_token: str = ""
    source_revision: int = Field(default=0, ge=0)
    source_fingerprint: str = ""
    changed_rows: list[CleanRowInspection] = Field(default_factory=list)
    changed_rows_total: int = Field(default=0, ge=0)
    exception_rows: list[CleanRowInspection] = Field(default_factory=list)
    exception_rows_total: int = Field(default=0, ge=0)


class ColumnValueCount(ContractModel):
    value: str
    count: int = Field(ge=0)


class ColumnValueCountsResponse(ContractModel):
    column: str
    total_distinct: int = Field(ge=0)
    values: list[ColumnValueCount]
    truncated: bool


class CleanApplyResponse(ContractModel):
    dataset: OverviewDataset
    transformation: CleanTransformation
    issues: list[CleanIssue]
    health: OverviewHealth


class CleanStateResponse(ContractModel):
    dataset: OverviewDataset
    issues: list[CleanIssue]
    history: list[CleanTransformation]
    health: OverviewHealth


class CleanUndoRequest(ContractModel):
    to_revision: int = Field(ge=0)


class CleanRecipeStep(ContractModel):
    """The response/output shape of one recipe step. A distinct
    CleanRecipeStepUpdate exists for the update request body: FastAPI generates
    separate "-Input"/"-Output" OpenAPI component schemas (an invalid TypeScript
    identifier once emitted verbatim) for any single model class referenced from
    both a request body and a response body, so the two contexts get their own
    classes instead of sharing this one."""

    step_id: str = Field(min_length=1)
    request: CleanTransformationRequest
    enabled: bool


class CleanRecipeStepInput(ContractModel):
    request: CleanTransformationRequest
    enabled: bool = True


class CleanRecipeStepUpdate(ContractModel):
    step_id: str = Field(min_length=1)
    request: CleanTransformationRequest
    enabled: bool


class CleanRecipeCreateRequest(ContractModel):
    name: str = Field(min_length=1, max_length=200)
    steps: list[CleanRecipeStepInput] = Field(default_factory=list)


class CleanRecipeStepsUpdateRequest(ContractModel):
    steps: list[CleanRecipeStepUpdate] = Field(min_length=1)


class CleanRecipe(ContractModel):
    recipe_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    version: int = Field(ge=1)
    steps: list[CleanRecipeStep]
    created_at: datetime


class CleanRecipeApplyResponse(ContractModel):
    dataset: OverviewDataset
    recipe_id: str
    recipe_version: int
    applied_steps: list[CleanTransformation]
    issues: list[CleanIssue]
    health: OverviewHealth


class CleanRecipeApplyRequest(ContractModel):
    review_token: str = Field(min_length=1)


class CleanRecipePreviewResponse(ContractModel):
    recipe_id: str
    recipe_version: int
    source_revision: int = Field(ge=0)
    source_fingerprint: str
    review_token: str
    before_sample: list[dict[str, Optional[Any]]]
    after_sample: list[dict[str, Optional[Any]]]
    step_impacts: list[int]
    projected_health: OverviewHealth


class CleanRecipeDraftPreviewRequest(ContractModel):
    steps: list[CleanRecipeStepInput] = Field(min_length=1)


class CleanRecipeDraftPreviewResponse(ContractModel):
    source_revision: int = Field(ge=0)
    source_fingerprint: str
    before_sample: list[dict[str, Optional[Any]]]
    after_sample: list[dict[str, Optional[Any]]]
    step_impacts: list[int]
    projected_health: OverviewHealth


class ValidationRuleKind(str, Enum):
    UNIQUENESS = "uniqueness"
    NONNEGATIVE = "nonnegative"
    DATE_ORDER = "date_order"
    PATTERN_FAMILY = "pattern_family"


class ValidationRuleCreateRequest(ContractModel):
    name: str = Field(min_length=1, max_length=200)
    kind: ValidationRuleKind
    column: Optional[str] = Field(default=None, min_length=1)
    before_column: Optional[str] = Field(default=None, min_length=1)
    after_column: Optional[str] = Field(default=None, min_length=1)
    accepted_family_signatures: Optional[list[str]] = Field(default=None, min_length=1, max_length=20)
    missing_value_policy: Optional[Literal["allow", "reject"]] = None
    group_by_column: Optional[str] = Field(default=None, min_length=1)
    group_value: Optional[str] = None


class ValidationRule(ContractModel):
    rule_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    kind: ValidationRuleKind
    column: Optional[str] = None
    before_column: Optional[str] = None
    after_column: Optional[str] = None
    accepted_family_signatures: Optional[list[str]] = None
    missing_value_policy: Optional[Literal["allow", "reject"]] = None
    group_by_column: Optional[str] = None
    group_value: Optional[str] = None
    created_at: datetime


class ValidationRunResult(ContractModel):
    rule: ValidationRule
    dataset_revision: int = Field(ge=0)
    total_checked: int = Field(ge=0)
    violation_count: int = Field(ge=0)
    passed: bool
    sample_violations: list[dict[str, Optional[Any]]] = Field(default_factory=list)
    violation_source_rows: list[str] = Field(default_factory=list)


# --- Clean Pattern Review v1 --------------------------------------------------
#
# A pattern finding is read-only discovery, never a mutation: it reports what
# format families a column's values fall into, with explicit sample-vs-full-scan
# provenance. A family's `signature` is a canonical, detector-generated token
# string (e.g. "LLL-NNNNNN" for 3 letters, a dash, 6 digits) - never a raw regex
# from the client - so extraction operations that reference a signature cannot
# smuggle in arbitrary user-supplied regular expressions.


class PatternDetectorKind(str, Enum):
    IDENTIFIER_STRUCTURE = "identifier_structure"
    NUMERIC_UNIT = "numeric_unit"
    DELIMITED_COMPOUND = "delimited_compound"
    DATE_AMBIGUITY = "date_ambiguity"


class PatternFamily(ContractModel):
    family_signature: str = Field(min_length=1, max_length=200)
    label: str = Field(min_length=1)
    matching_count: int = Field(ge=0)
    example_values: list[str] = Field(default_factory=list)


class PatternFinding(ContractModel):
    finding_id: str = Field(min_length=1)
    dataset_id: str = Field(min_length=1)
    column: str = Field(min_length=1)
    detector_kind: PatternDetectorKind
    detector_version: int = Field(ge=1)
    source_revision: int = Field(ge=0)
    source_fingerprint: str = Field(min_length=16)
    rows_examined: int = Field(ge=0)
    total_rows: int = Field(ge=0)
    sampling_method: Literal["bounded_sample", "full_scan"]
    verified: bool
    families: list[PatternFamily] = Field(default_factory=list)
    missing_count: int = Field(ge=0)
    exception_count: int = Field(ge=0)
    nonmatching_count: int = Field(default=0, ge=0)
    exception_examples: list[str] = Field(default_factory=list)
    exception_source_rows: list[str] = Field(default_factory=list)
    group_by_column: Optional[str] = None
    group_value: Optional[str] = None
    insufficient_evidence: bool = False
    created_at: datetime


class PatternScanRequest(ContractModel):
    column: str = Field(min_length=1)
    detector_kind: Optional[PatternDetectorKind] = None
    group_by_column: Optional[str] = Field(default=None, min_length=1)
    group_value: Optional[str] = None


class PatternExceptionPageRequest(ContractModel):
    detector_kind: PatternDetectorKind
    reviewed_source_revision: int = Field(ge=0)
    reviewed_source_fingerprint: str = Field(min_length=16)
    verified: bool = False
    group_by_column: Optional[str] = Field(default=None, min_length=1)
    group_value: Optional[str] = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=25, ge=1, le=100)


class PatternExceptionRow(ContractModel):
    source_row: str
    value: str


class PatternExceptionPage(ContractModel):
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1)
    rows: list[PatternExceptionRow] = Field(default_factory=list)


class PatternVerifyJobState(str, Enum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    CANCELLED = "cancelled"
    FAILED = "failed"


class PatternVerifyJobStatus(ContractModel):
    job_id: str = Field(min_length=1)
    state: PatternVerifyJobState
    rows_checked: int = Field(ge=0)
    rows_total: int = Field(ge=0)
    finding: Optional[PatternFinding] = None
    error: Optional[str] = None


class PatternReviewDecisionKind(str, Enum):
    ACCEPT_FAMILY = "accept_family"
    IGNORE_REVISION = "ignore_revision"
    SUPPRESS_RULE = "suppress_rule"


class PatternReviewDecisionRequest(ContractModel):
    column: str = Field(min_length=1)
    decision: PatternReviewDecisionKind
    family_signatures: Optional[list[str]] = Field(default=None, min_length=1, max_length=20)
    detector_kind: Optional[PatternDetectorKind] = None
    detector_version: Optional[int] = Field(default=None, ge=1)
    revokes_decision_id: Optional[str] = Field(default=None, min_length=1)
    reviewed_source_revision: Optional[int] = Field(default=None, ge=0)
    reviewed_source_fingerprint: Optional[str] = Field(default=None, min_length=16)


class PatternReviewDecision(ContractModel):
    decision_id: str = Field(min_length=1)
    dataset_id: str = Field(min_length=1)
    column: str = Field(min_length=1)
    decision: PatternReviewDecisionKind
    family_signatures: list[str] = Field(default_factory=list)
    detector_kind: Optional[PatternDetectorKind] = None
    detector_version: Optional[int] = None
    revokes_decision_id: Optional[str] = None
    revoked: bool = False
    source_revision: int = Field(ge=0)
    source_fingerprint: str = Field(min_length=16)
    created_at: datetime


class AtlasCleanAction(str, Enum):
    EXPLAIN_ISSUE = "explain_issue"
    PROPOSE_FIX = "propose_fix"
    COMPARE_BEFORE_AFTER = "compare_before_after"


class AtlasCleanRequest(ContractModel):
    action: AtlasCleanAction
    issue_id: Optional[str] = None


class AtlasCleanResponse(ContractModel):
    action: AtlasCleanAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]
    proposed_operation: Optional[CleanTransformationRequest] = None


# --- Phase 6B: Visualize ------------------------------------------------------


class VizMark(str, Enum):
    BAR = "bar"
    HORIZONTAL_BAR = "horizontal_bar"
    LINE = "line"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    BOX = "box"


class VizIntent(str, Enum):
    COMPARISON = "comparison"
    DISTRIBUTION = "distribution"
    RELATIONSHIP = "relationship"
    COMPOSITION = "composition"
    TREND = "trend"
    RANKING = "ranking"


class VizAggregation(str, Enum):
    COUNT = "count"
    SUM = "sum"
    MEAN = "mean"
    MEDIAN = "median"
    NONE = "none"


class VizSortBy(str, Enum):
    """Explicit, persisted sort order for a chart's categories.

    ``None`` on the spec preserves each mark's existing default (value-descending
    for bar/horizontal_bar/box, chronological index order for line) rather than
    silently re-sorting every previously-saved chart the first time this field
    shipped.
    """

    VALUE_DESC = "value_desc"
    VALUE_ASC = "value_asc"
    LABEL_ASC = "label_asc"
    LABEL_DESC = "label_desc"


# A fixed, small allow-list, not a free-form currency code: this is a display
# hint only (symbol/placement), never a value conversion, so there is no sense
# in which an unsupported code could be "wrong" vs. simply unimplemented.
VIZ_CURRENCIES = ("USD", "EUR", "GBP", "INR", "JPY")


class VisualizationSpec(ContractModel):
    mark: VizMark
    intent: VizIntent
    dimension: Optional[str] = None
    measure: Optional[str] = None
    aggregation: VizAggregation
    filters: dict[str, Any] = Field(default_factory=dict)
    max_categories: int = Field(default=20, ge=1, le=200)
    histogram_bins: Optional[int] = Field(default=None, ge=2, le=100)
    x_label: Optional[str] = Field(default=None, max_length=100)
    y_label: Optional[str] = Field(default=None, max_length=100)
    unit: Optional[str] = Field(default=None, max_length=40)
    reference_line: Optional[float] = None
    annotation: Optional[str] = Field(default=None, max_length=500)
    facet: Optional[str] = None
    sort_by: Optional[VizSortBy] = None
    axis_start: Optional[float] = None
    currency: Optional[str] = Field(default=None, max_length=8)

    @model_validator(mode="after")
    def _validate_currency(self) -> "VisualizationSpec":
        if self.currency is not None and self.currency not in VIZ_CURRENCIES:
            raise ValueError(f"currency must be one of {VIZ_CURRENCIES} or omitted; got {self.currency!r}.")
        return self


class VisualizationSuggestion(ContractModel):
    spec: VisualizationSpec
    rationale: str = Field(min_length=1)
    alternatives: list[VizMark] = Field(default_factory=list)


class WorkspaceProposalHistoryEntry(ContractModel):
    """One prior turn of the same bounded conversation, sent back so a
    follow-up question has real context - never stored or replayed beyond
    what the caller itself sends for this one request."""

    intent: str = Field(min_length=1, max_length=500)
    explanation: str = Field(min_length=1, max_length=500)


class WorkspaceProposalRequest(ContractModel):
    kind: Literal["clean", "chart", "sql", "forecast"]
    dataset_id: str = Field(min_length=1)
    intent: str = Field(min_length=3, max_length=500)
    expected_revision: Optional[int] = Field(default=None, ge=0)
    selected_operation: Optional[str] = Field(default=None, max_length=80)
    selected_column: Optional[str] = Field(default=None, max_length=200)
    selected_parameters: dict[str, Any] = Field(default_factory=dict, max_length=20)
    history: list[WorkspaceProposalHistoryEntry] = Field(default_factory=list, max_length=5)


class WorkspaceProposalClarificationChoice(ContractModel):
    label: str = Field(min_length=1, max_length=120)
    """The CleanTransformationRequest field values this choice sets if picked
    - e.g. {"date_format": "%d/%m/%Y"}. Applied on top of clean_operation,
    never as a separate, untyped instruction."""
    parameters: dict[str, Any] = Field(default_factory=dict, max_length=10)


class WorkspaceProposalClarification(ContractModel):
    """A bounded, resumable question with explicit permitted choices - never
    a second free-text "ask Atlas again" loop. Always answered by picking
    one of `choices`, which re-runs the same preview with that choice's
    parameters merged in; nothing is applied from answering alone."""
    question: str = Field(min_length=1, max_length=500)
    column: Optional[str] = Field(default=None, max_length=200)
    choices: list[WorkspaceProposalClarificationChoice] = Field(min_length=2, max_length=6)


class WorkspaceProposalResponse(ContractModel):
    kind: Literal["clean", "chart", "sql", "forecast"]
    provider: Literal["ollama", "unavailable"]
    """The Ollama model that actually answered, when no PRISM_OLLAMA_MODEL is
    configured and one was chosen from whatever is installed - this lane
    picks from real local models, never a fixed name, so the analyst must be
    able to see which one actually ran rather than trust an unlabeled
    answer."""
    model: Optional[str] = None
    explanation: str
    evidence: list[str] = Field(default_factory=list)
    clean_operation: Optional[CleanTransformationRequest] = None
    clean_preview: Optional[CleanPreviewResponse] = None
    clarification: Optional[WorkspaceProposalClarification] = None
    chart_spec: Optional[VisualizationSpec] = None
    chart_preview: Optional[VisualizationDataResponse] = None
    sql_draft: Optional[str] = None
    # The model only ever proposes *which* columns/horizon to forecast; the
    # forecast itself, its baseline comparison and every metric always come
    # from execute_forecast() (the same deterministic path the manual
    # controls use), never from the model's own claims.
    forecast_request: Optional["ForecastRequest"] = None
    forecast_result: Optional["ForecastResult"] = None
    # True only when the intent asked about a target/goal but gave no
    # explicit number - distinct from not mentioning a target at all, so
    # the UI can prompt for the missing number specifically rather than
    # silently proceeding without target analysis.
    target_requested_without_a_value: bool = False


class BoxStats(ContractModel):
    q1: float
    median: float
    q3: float
    whisker_low: float
    whisker_high: float
    outliers: list[float] = Field(default_factory=list)


class VisualizationDatum(ContractModel):
    label: str
    value: float
    x: Optional[float] = None
    box: Optional[BoxStats] = None
    bin_start: Optional[float] = None
    bin_end: Optional[float] = None


class VisualizationFacet(ContractModel):
    value: str
    data: list[VisualizationDatum]


class VisualizationDataResponse(ContractModel):
    spec: VisualizationSpec
    data: list[VisualizationDatum]
    truncated: bool
    warnings: list[str] = Field(default_factory=list)
    provenance: OverviewProvenance
    facets: list[VisualizationFacet] = Field(default_factory=list)


class ChartDrillDownRequest(ContractModel):
    spec: VisualizationSpec
    dimension_value: Optional[str] = None
    x_value: Optional[float] = None
    y_value: Optional[float] = None
    bin_start: Optional[float] = None
    bin_end: Optional[float] = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=500)


class ChartDrillDownResponse(ContractModel):
    total_matching_rows: int = Field(ge=0)
    rows: list[dict[str, Optional[Any]]]
    offset: int = Field(ge=0)
    limit: int = Field(ge=1)
    truncated: bool
    filters_applied: dict[str, Any] = Field(default_factory=dict)


class AtlasVisualizeAction(str, Enum):
    EXPLAIN_CHART = "explain_chart"
    IDENTIFY_ANOMALY = "identify_anomaly"
    PROPOSE_ALTERNATIVE = "propose_alternative"


class AtlasVisualizeRequest(ContractModel):
    action: AtlasVisualizeAction
    spec: VisualizationSpec


class AtlasVisualizeResponse(ContractModel):
    action: AtlasVisualizeAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]


# --- Phase 7A: Stats Lab -------------------------------------------------------


class StatTestKind(str, Enum):
    TTEST = "ttest"
    ANOVA = "anova"
    CHI2 = "chi2"
    PEARSON = "pearson"


class StatNormalityCheck(ContractModel):
    subject: str = Field(min_length=1)
    p_value: Optional[float] = None
    is_normal: Optional[bool] = None
    note: str = ""


class StatSuggestionResponse(ContractModel):
    col_a: str = Field(min_length=1)
    col_b: str = Field(min_length=1)
    test: Optional[StatTestKind] = None
    reason: Optional[str] = None
    numeric_col: Optional[str] = None
    cat_col: Optional[str] = None
    error: Optional[str] = None


class StatTestRequest(ContractModel):
    test: StatTestKind
    col_a: str = Field(min_length=1)
    col_b: str = Field(min_length=1)
    numeric_col: Optional[str] = None
    cat_col: Optional[str] = None


class StatTestResult(ContractModel):
    test: StatTestKind
    statistic: float
    p_value: float = Field(ge=0, le=1)
    effect_size: float
    effect_size_name: str = Field(min_length=1)
    effect_size_label: Literal["negligible", "small", "medium", "large"]
    groups: dict[str, int] = Field(default_factory=dict)
    means: dict[str, float] = Field(default_factory=dict)
    dof: Optional[int] = None
    n: Optional[int] = None
    low_expected_pct: Optional[float] = None
    normality: list[StatNormalityCheck] = Field(default_factory=list)
    significant: bool
    interpretation: str = Field(min_length=1)
    evidence_statement: str = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)
    provenance: OverviewProvenance


class AtlasStatsAction(str, Enum):
    EXPLAIN_TEST = "explain_test"
    EXPLAIN_ASSUMPTIONS = "explain_assumptions"
    EXPLAIN_EFFECT_SIZE = "explain_effect_size"
    RECOMMEND_NEXT_STEP = "recommend_next_step"


class AtlasStatsRequest(ContractModel):
    action: AtlasStatsAction
    col_a: str = Field(min_length=1)
    col_b: str = Field(min_length=1)


class AtlasStatsResponse(ContractModel):
    action: AtlasStatsAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]


# --- Phase 7B: Forecasting -----------------------------------------------------


class ForecastPoint(ContractModel):
    timestamp: datetime
    value: float


class ForecastInterval(ContractModel):
    timestamp: datetime
    lower: float
    upper: float


class ForecastMetrics(ContractModel):
    mae: Optional[float] = None
    rmse: Optional[float] = None
    mape: Optional[float] = None
    holdout_points: int = Field(default=0, ge=0)
    note: str = ""
    # A model's own holdout error means nothing on its own — only whether it beats
    # the trivial "nothing changes" baseline says the model earned its complexity.
    # Computed over the exact same holdout window and actuals as mae/rmse/mape above.
    naive_method: str = ""
    naive_mae: Optional[float] = None
    naive_rmse: Optional[float] = None
    naive_mape: Optional[float] = None
    beats_naive: Optional[bool] = None
    # The actual dates the holdout evaluated, not just how many points -- a
    # count alone doesn't tell the user *which* period the metrics describe.
    holdout_start: Optional[datetime] = None
    holdout_end: Optional[datetime] = None


class ForecastRequest(ContractModel):
    datetime_col: str = Field(min_length=1)
    numeric_col: str = Field(min_length=1)
    horizon: int = Field(default=12, ge=1, le=365)
    # Optional, and deliberately a single cumulative figure over the whole
    # horizon - "a cumulative three-month target compared against cumulative
    # sales, not the final month's forecast alone." Omitting it is a normal,
    # fully supported path: forecasting proceeds without target analysis.
    target_value: Optional[float] = None


class ForecastTrendSeasonality(ContractModel):
    """Reuses decompose_series()/decomposition_verdict() exactly - the same
    deterministic computation Decompose mode uses - never a second,
    parallel implementation. Absent (not zero/empty) when the series has no
    standard seasonal cycle or not enough history for one; the UI must not
    invent a verdict in that case."""
    seasonal_period: int = Field(ge=1)
    trend_strength: float = Field(ge=0, le=1)
    seasonal_strength: float = Field(ge=0, le=1)
    verdict: str = Field(min_length=1)


class ForecastTargetGap(ContractModel):
    """Pure arithmetic: cumulative_forecast is the SUM of every point in
    `forecast` (the full horizon), never a single period's value - the
    defect this type exists to prevent is comparing a monthly target
    against one month's forecast instead of the sum of all of them."""
    target_value: float
    cumulative_forecast: float
    gap: float  # target_value - cumulative_forecast; positive means short of target
    on_track: bool
    horizon_start: datetime
    horizon_end: datetime
    note: str = Field(min_length=1)


class ForecastResult(ContractModel):
    datetime_col: str
    numeric_col: str
    frequency: str
    model_used: str = Field(min_length=1)
    horizon: int = Field(ge=1)
    observed: list[ForecastPoint]
    forecast: list[ForecastPoint]
    intervals: list[ForecastInterval]
    metrics: ForecastMetrics
    caveat: str = Field(min_length=1)
    warnings: list[str] = Field(default_factory=list)
    provenance: OverviewProvenance
    trend_seasonality: Optional[ForecastTrendSeasonality] = None
    target_gap: Optional[ForecastTargetGap] = None


class ScenarioRequest(ContractModel):
    datetime_col: str = Field(min_length=1)
    numeric_col: str = Field(min_length=1)
    horizon: int = Field(default=12, ge=1, le=365)
    target_value: Optional[float] = None
    # One or more explicit, user-stated percentage adjustments to compare
    # side by side (e.g. "+5%, +10%, +15%") - never a range the system picks,
    # never an inferred or model-estimated change.
    assumed_change_pcts: list[float] = Field(min_length=1, max_length=10)


class ScenarioOutcome(ContractModel):
    assumed_change_pct: float
    # baseline.forecast's points scaled by (1 + assumed_change_pct/100) -
    # arithmetic on the already-computed deterministic forecast, never a
    # separately fitted or re-estimated model.
    scenario_forecast: list[ForecastPoint]
    target_gap: Optional[ForecastTargetGap] = None


class ScenarioResult(ContractModel):
    # The unmodified, ordinary forecast for this exact configuration -
    # "preserve the original analysis when comparing scenarios": every
    # scenario outcome is a transformation of this, computed once, not a
    # separate re-fit per scenario.
    baseline: ForecastResult
    outcomes: list[ScenarioOutcome]
    # Pure arithmetic: the single uniform percentage change that would make
    # the baseline's cumulative forecast exactly equal the stated target -
    # absent when no target was given. Never a probability, never a claim
    # that any specific action produces this change.
    required_change_pct_to_hit_target: Optional[float] = None
    assumptions_note: str = Field(min_length=1)


class DecomposeRequest(ContractModel):
    datetime_col: str = Field(min_length=1)
    numeric_col: str = Field(min_length=1)


class DecompositionResult(ContractModel):
    datetime_col: str
    numeric_col: str
    seasonal_period: int = Field(ge=1)
    trend_strength: float = Field(ge=0, le=1)
    seasonal_strength: float = Field(ge=0, le=1)
    observed: list[ForecastPoint]
    trend: list[ForecastPoint]
    seasonal: list[ForecastPoint]
    resid: list[ForecastPoint]
    verdict: str = Field(min_length=1)
    provenance: OverviewProvenance


class ChangepointRequest(ContractModel):
    datetime_col: str = Field(min_length=1)
    numeric_col: str = Field(min_length=1)
    max_changepoints: int = Field(default=5, ge=1, le=20)


class ChangepointFinding(ContractModel):
    position: int = Field(ge=0)
    timestamp: datetime
    before_mean: float
    after_mean: float
    delta: float
    pct_change: Optional[float] = None
    before_n: int = Field(ge=0)
    after_n: int = Field(ge=0)


class ChangepointResult(ContractModel):
    datetime_col: str
    numeric_col: str
    observed: list[ForecastPoint]
    changepoints: list[ChangepointFinding]
    n_segments: int = Field(ge=1)
    verdict: str = Field(min_length=1)
    provenance: OverviewProvenance


class AtlasForecastAction(str, Enum):
    EXPLAIN_METHOD = "explain_method"
    EXPLAIN_TREND = "explain_trend"
    EXPLAIN_SEASONALITY = "explain_seasonality"
    EXPLAIN_CHANGEPOINTS = "explain_changepoints"
    EXPLAIN_INTERVALS = "explain_intervals"


class AtlasForecastRequest(ContractModel):
    action: AtlasForecastAction
    datetime_col: str = Field(min_length=1)
    numeric_col: str = Field(min_length=1)


class AtlasForecastResponse(ContractModel):
    action: AtlasForecastAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]


# --- Phase 7C: ML Lab -----------------------------------------------------------


class MlSuggestionType(str, Enum):
    ENCODE = "encode"
    SCALE = "scale"
    DATETIME_EXPAND = "datetime_expand"
    INTERACTION = "interaction"


class MlFeatureSuggestion(ContractModel):
    kind: MlSuggestionType
    column: Optional[str] = None
    columns: Optional[list[str]] = None
    method: Optional[str] = None
    reason: str = Field(min_length=1)


class MlFeatureSuggestionsResponse(ContractModel):
    target_col: str
    suggestions: list[MlFeatureSuggestion]


class MlApplyFeatureRequest(ContractModel):
    suggestion: MlFeatureSuggestion


class MlApplyFeatureResponse(ContractModel):
    dataset: OverviewDataset
    description: str = Field(min_length=1)
    provenance: OverviewProvenance


class MlTaskType(str, Enum):
    CLASSIFICATION = "classification"
    REGRESSION = "regression"


class MlTaskDetectionResponse(ContractModel):
    target_col: str
    task_type: MlTaskType
    reason: str = Field(min_length=1)


class MlImbalanceInfo(ContractModel):
    target_col: str
    counts: dict[str, int]
    proportions_pct: dict[str, float]
    minority_pct: float
    is_imbalanced: bool
    explanation: str = Field(min_length=1)


class MlCvMetric(ContractModel):
    mean: float
    std: float


class MlCvResult(ContractModel):
    results: dict[str, dict[str, MlCvMetric]]
    n_splits: int = Field(ge=2)


class MlFeatureImportance(ContractModel):
    feature: str
    importance: float


class MlBaselineRequest(ContractModel):
    feature_cols: list[str] = Field(min_length=1)
    target_col: str = Field(min_length=1)
    task_type: Optional[MlTaskType] = None
    use_smote: bool = False


class MlBaselineResult(ContractModel):
    task_type: MlTaskType
    results: dict[str, dict[str, float]]
    confusion_matrix: Optional[list[list[int]]] = None
    confusion_labels: Optional[list[str]] = None
    feature_importances: list[MlFeatureImportance]
    n_train: int = Field(ge=0)
    n_test: int = Field(ge=0)
    smote_before_after: Optional[dict[str, Any]] = None
    cv: Optional[MlCvResult] = None
    cv_error: Optional[str] = None
    verdict: str = Field(min_length=1)
    leakage_note: str = Field(min_length=1)
    provenance: OverviewProvenance


class MlFeatureSelectionRequest(ContractModel):
    feature_cols: list[str] = Field(min_length=1)
    target_col: str = Field(min_length=1)
    task_type: Optional[MlTaskType] = None
    top_k: Optional[int] = Field(default=None, ge=1)


class MlFeatureRankingRow(ContractModel):
    feature: str
    mutual_info: float
    mutual_info_rank: float
    l1_coef_abs: float
    l1_rank: float
    rfe_selected: bool
    rfe_rank: float
    consensus_votes: int = Field(ge=0, le=3)
    consensus_rank: float


class MlFeatureSelectionResult(ContractModel):
    task_type: MlTaskType
    top_k: int = Field(ge=1)
    n_features: int = Field(ge=1)
    ranking: list[MlFeatureRankingRow]
    recommended_features: list[str]
    provenance: OverviewProvenance


class MlShapRequest(ContractModel):
    feature_cols: list[str] = Field(min_length=1)
    target_col: str = Field(min_length=1)
    task_type: Optional[MlTaskType] = None


class MlShapImportance(ContractModel):
    feature: str
    mean_abs_shap: float


class MlShapResult(ContractModel):
    task_type: MlTaskType
    model_explained: str = Field(min_length=1)
    global_importance: list[MlShapImportance]
    note: str = Field(min_length=1)
    provenance: OverviewProvenance


class AtlasMlAction(str, Enum):
    EXPLAIN_TASK_TYPE = "explain_task_type"
    COMPARE_MODELS = "compare_models"
    EXPLAIN_CROSS_VALIDATION = "explain_cross_validation"
    EXPLAIN_IMBALANCE = "explain_imbalance"
    EXPLAIN_FEATURE_IMPORTANCE = "explain_feature_importance"
    IDENTIFY_OVERFITTING = "identify_overfitting"


class AtlasMlRequest(ContractModel):
    action: AtlasMlAction
    feature_cols: list[str] = Field(min_length=1)
    target_col: str = Field(min_length=1)
    task_type: Optional[MlTaskType] = None


class AtlasMlResponse(ContractModel):
    action: AtlasMlAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]


class AtlasLineageAction(str, Enum):
    EXPLAIN_PROVENANCE = "explain_provenance"
    EXPLAIN_STALENESS = "explain_staleness"
    EXPLAIN_LINEAGE = "explain_lineage"
    COMPARE_VERSIONS = "compare_versions"
    RECOMMEND_RERUNS = "recommend_reruns"
    EXPLAIN_EVIDENCE = "explain_evidence"


class AtlasLineageRequest(ContractModel):
    action: AtlasLineageAction
    compare_to_object_id: Optional[str] = None


class AtlasLineageResponse(ContractModel):
    action: AtlasLineageAction
    summary: str = Field(min_length=1)
    uncertainty: str = Field(min_length=1)
    evidence: list[AtlasEvidence]
    limitation: Optional[str] = None


# --- Phase 10: Atlas Local Intelligence Foundry ------------------------------


class AtlasModelProviderName(str, Enum):
    DETERMINISTIC = "deterministic"
    OLLAMA = "ollama"


class AtlasProviderCapability(str, Enum):
    STRUCTURED_PLANNING = "structured_planning"
    LOCAL_INFERENCE = "local_inference"
    STREAMING = "streaming"


class AtlasModelProviderCapabilities(ContractModel):
    provider: AtlasModelProviderName
    available: bool
    capabilities: list[AtlasProviderCapability] = Field(default_factory=list)
    raw_data_policy: Literal["never", "explicitly_authorized"] = "never"
    detail: str = Field(min_length=1)


class AtlasPlanState(str, Enum):
    DRAFT = "draft"
    RUNNING = "running"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AtlasStepState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING = "waiting"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BLOCKED = "blocked"


class AtlasStepKind(str, Enum):
    PROFILE_DATASET = "profile_dataset"
    DATA_QUALITY = "data_quality"
    SQL_QUESTION = "sql_question"
    METHODOLOGY_REVIEW = "methodology_review"
    STATISTICAL_ANALYSIS = "statistical_analysis"
    FORECAST = "forecast"
    MACHINE_LEARNING = "machine_learning"
    VISUALIZATION = "visualization"
    EXPLAIN_HISTORY = "explain_history"
    PYTHON_ANALYSIS = "python_analysis"
    RESEARCH = "research"
    AUDIT_EVIDENCE = "audit_evidence"


class AtlasSpecialistId(str, Enum):
    ATLAS = "atlas"
    SCOUT = "scout"
    CURATOR = "curator"
    QUERY = "query"
    STAT = "stat"
    AUDITOR = "auditor"


class AtlasSpecialistIdentity(ContractModel):
    specialist: AtlasSpecialistId
    display_name: str = Field(min_length=1, max_length=80)
    role: str = Field(min_length=1, max_length=240)
    visible: bool = True
    speaks_to_user: bool = False


class AtlasEvidenceReference(ContractModel):
    evidence_id: str = Field(min_length=1, max_length=200)
    kind: Literal["dataset_revision", "overview_profile", "analytical_object", "tool_output", "web_research", "memory", "project_knowledge"]
    summary: str = Field(min_length=1, max_length=1_000)
    dataset_id: Optional[str] = None
    dataset_revision: Optional[int] = Field(default=None, ge=0)
    source_fingerprint: Optional[str] = Field(default=None, min_length=16)


class AtlasPlanStep(ContractModel):
    step_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=240)
    kind: AtlasStepKind
    specialist: AtlasSpecialistId
    tool_name: str = Field(min_length=1, max_length=120)
    rationale: str = Field(default="", max_length=1_000)
    dependencies: list[str] = Field(default_factory=list, max_length=20)
    tool_args: dict[str, object] = Field(default_factory=dict)
    expected_evidence: list[str] = Field(default_factory=list, max_length=20)
    state: AtlasStepState = AtlasStepState.PENDING
    max_attempts: int = Field(default=3, ge=1, le=3)
    attempts: int = Field(default=0, ge=0, le=3)
    requires_approval: bool = False
    evidence: list[AtlasEvidenceReference] = Field(default_factory=list)
    error: Optional[str] = None


class AtlasStructuredPlan(ContractModel):
    plan_id: str = Field(min_length=1, max_length=120)
    objective: str = Field(min_length=1, max_length=2_000)
    dataset_id: str = Field(min_length=1)
    state: AtlasPlanState = AtlasPlanState.DRAFT
    provider: AtlasModelProviderName
    steps: list[AtlasPlanStep] = Field(min_length=1, max_length=20)
    created_at: datetime


class AtlasCouncilConclusion(ContractModel):
    specialist: AtlasSpecialistId
    conclusion: str = Field(min_length=1, max_length=2_000)
    confidence: Literal["low", "medium", "high"]
    objections: list[str] = Field(default_factory=list)
    evidence: list[AtlasEvidenceReference] = Field(default_factory=list)


class AtlasRunEventType(str, Enum):
    RUN_CREATED = "run_created"
    PLAN_CREATED = "plan_created"
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    COUNCIL_CONCLUSION = "council_conclusion"
    CLARIFICATION_REQUESTED = "clarification_requested"
    CLARIFICATION_ANSWERED = "clarification_answered"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
    RUN_CANCELLED = "run_cancelled"
    DEEP_REFINEMENT_QUEUED = "deep_refinement_queued"
    DEEP_REFINEMENT_READY = "deep_refinement_ready"
    DEEP_REFINEMENT_FAILED = "deep_refinement_failed"
    DEEP_REFINEMENT_ACCEPTED = "deep_refinement_accepted"


class AtlasRunEvent(ContractModel):
    event_id: str = Field(min_length=1, max_length=120)
    run_id: str = Field(min_length=1, max_length=120)
    sequence: int = Field(ge=1)
    type: AtlasRunEventType
    occurred_at: datetime
    specialist: Optional[AtlasSpecialistId] = None
    step_id: Optional[str] = None
    payload: dict[str, object] = Field(default_factory=dict)


class AtlasFeatureDeclaration(ContractModel):
    """Declared lineage, never proof that a feature is available in production."""

    name: str = Field(min_length=1, max_length=120)
    derived_from: list[str] = Field(default_factory=list, max_length=100)
    outcome_proxy: bool = False
    post_outcome: bool = False
    available_at: Optional[datetime] = None
    lag: Optional[int] = None
    window_start_offset: Optional[int] = None
    window_end_offset: Optional[int] = None
    label_window_overlap: bool = False


class AtlasGuardrailContext(ContractModel):
    target: Optional[str] = Field(default=None, min_length=1, max_length=120)
    prediction_cutoff: Optional[datetime] = None
    features: list[AtlasFeatureDeclaration] = Field(default_factory=list, max_length=100)
    evidence_object_ids: list[str] = Field(default_factory=list, max_length=20)
    evidence_metric: Optional[str] = Field(default=None, min_length=1, max_length=120)


class AtlasSqlAnalysis(ContractModel):
    """A bounded aggregate over the run's uploaded dataset; never raw model SQL."""

    aggregate: Literal["count", "sum", "avg", "min", "max"]
    measure: Optional[str] = Field(default=None, min_length=1, max_length=200)
    group_by: Optional[str] = Field(default=None, min_length=1, max_length=200)
    filter_column: Optional[str] = Field(default=None, min_length=1, max_length=200)
    filter_value: Optional[str | int | float | bool] = None
    join_dataset_id: Optional[str] = Field(default=None, min_length=1, max_length=255)
    join_left_key: Optional[str] = Field(default=None, min_length=1, max_length=200)
    join_right_key: Optional[str] = Field(default=None, min_length=1, max_length=200)
    join_cardinality: Optional[Literal["many_to_one", "one_to_one"]] = None
    group_source: Literal["data", "joined"] = "data"


class AtlasStatAnalysis(ContractModel):
    """Declared Stats Lab method, columns, and the supported study design."""

    test: StatTestKind
    col_a: str = Field(min_length=1, max_length=200)
    col_b: str = Field(min_length=1, max_length=200)
    design: Literal["independent_groups", "one_way_groups", "linear_association", "categorical_association"]


class AtlasRunRequest(ContractModel):
    dataset_id: str = Field(min_length=1)
    objective: str = Field(min_length=3, max_length=2_000)
    idempotency_key: Optional[str] = Field(default=None, min_length=8, max_length=120)
    guardrail_context: Optional[AtlasGuardrailContext] = None
    sql_analysis: Optional[AtlasSqlAnalysis] = None
    stat_analysis: Optional[AtlasStatAnalysis] = None


class AtlasClarification(ContractModel):
    question_id: str = Field(min_length=1, max_length=120)
    step_id: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=1_000)
    state: Literal["open", "answered"] = "open"
    answer: Optional[AtlasStatAnalysis] = None
    created_at: datetime
    answered_at: Optional[datetime] = None


class AtlasSpecialistMessage(ContractModel):
    """A persisted contribution with explicit origin, never a step-label transcript."""

    message_id: str = Field(min_length=1, max_length=120)
    sequence: int = Field(ge=1)
    specialist: AtlasSpecialistId
    task_id: str = Field(min_length=1, max_length=120)
    kind: Literal["computed_observation", "proposal", "objection", "resolution", "human_note", "review_unavailable"]
    origin: Literal["deterministic_service", "model", "human"]
    content: str = Field(min_length=1, max_length=2_000)
    input_refs: list[str] = Field(default_factory=list, max_length=20)
    reply_to: Optional[str] = Field(default=None, max_length=120)
    model_binding: Optional[str] = Field(default=None, max_length=240)
    occurred_at: datetime


class AtlasRunResponse(ContractModel):
    run_id: str = Field(min_length=1, max_length=120)
    plan: AtlasStructuredPlan
    answer: Optional[str] = None
    uncertainty: Optional[str] = None
    evidence: list[AtlasEvidenceReference] = Field(default_factory=list)
    council: list[AtlasCouncilConclusion] = Field(default_factory=list)
    events: list[AtlasRunEvent] = Field(default_factory=list)
    clarifications: list[AtlasClarification] = Field(default_factory=list)
    messages: list[AtlasSpecialistMessage] = Field(default_factory=list)
    cancellation_requested: bool = False
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AtlasInterventionWriteRequest(ContractModel):
    target_id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=2_000)


class AtlasInterventionRecord(ContractModel):
    intervention_id: str = Field(min_length=1, max_length=140)
    run_id: str = Field(min_length=1, max_length=120)
    target_id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=2_000)
    author: Literal["human"] = "human"
    created_at: datetime


class AtlasDeepRefinementState(str, Enum):
    UNAVAILABLE = "unavailable"
    QUEUED = "queued"
    RUNNING = "running"
    READY = "ready"
    FAILED = "failed"
    ACCEPTING = "accepting"
    ACCEPTED = "accepted"


class AtlasDeepRefinement(ContractModel):
    run_id: str = Field(min_length=1, max_length=120)
    state: AtlasDeepRefinementState
    reason: str = Field(max_length=500)
    candidate_id: Optional[str] = None
    runtime_model: Optional[str] = None
    runtime_model_digest: Optional[str] = None
    dataset_revision: Optional[int] = None
    source_fingerprint: Optional[str] = None
    proposed_steps: list[AtlasPlanStep] = Field(default_factory=list)
    accepted_run_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AtlasMemoryScope(str, Enum):
    SESSION = "session"
    PROJECT = "project"
    WORKSPACE = "workspace"
    GLOBAL = "global"


class AtlasMemoryClass(str, Enum):
    DATA_EVIDENCE = "data_evidence"
    PROJECT_KNOWLEDGE = "project_knowledge"
    USER_MEMORY = "user_memory"
    MODEL_KNOWLEDGE = "model_knowledge"
    WEB_RESEARCH = "web_research"


class AtlasMemoryRecord(ContractModel):
    memory_id: str = Field(min_length=1)
    scope: AtlasMemoryScope
    knowledge_class: AtlasMemoryClass
    content: str = Field(min_length=1, max_length=8_000)
    source: str = Field(min_length=1, max_length=500)
    confidence: Literal["low", "medium", "high"]
    timestamp: datetime
    source_ref: Optional[str] = None
    workspace_id: Optional[str] = None
    sensitivity: Literal["public", "internal", "private", "restricted"] = "internal"
    user_editable: bool = True
    deletable: bool = True
    provenance: list[AtlasEvidenceReference] = Field(default_factory=list)
    reinforcement: int = Field(default=0, ge=0)
    last_used: Optional[datetime] = None
    contradictions: list[str] = Field(default_factory=list)
    superseded_by: Optional[str] = None
    project_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None


class AtlasMemoryWriteRequest(ContractModel):
    scope: AtlasMemoryScope
    knowledge_class: AtlasMemoryClass
    content: str = Field(min_length=1, max_length=8_000)
    source: str = Field(min_length=1, max_length=500)
    source_ref: Optional[str] = Field(default=None, max_length=2_000)
    confidence: Literal["low", "medium", "high"] = "medium"
    project_id: Optional[str] = Field(default=None, max_length=200)
    workspace_id: Optional[str] = Field(default=None, max_length=200)
    sensitivity: Literal["public", "internal", "private", "restricted"] = "internal"
    user_editable: bool = True
    provenance: list[AtlasEvidenceReference] = Field(default_factory=list)


class AtlasMemoryQuery(ContractModel):
    scope: Optional[AtlasMemoryScope] = None
    knowledge_class: Optional[AtlasMemoryClass] = None
    project_id: Optional[str] = None
    workspace_id: Optional[str] = None
    min_confidence: Optional[Literal["low", "medium", "high"]] = None
    updated_after: Optional[datetime] = None
    limit: int = Field(default=25, ge=1, le=100)


class AtlasKnowledgeSourceRequest(ContractModel):
    project_id: str = Field(min_length=1, max_length=200)
    source_ref: str = Field(min_length=1, max_length=2_000)
    content: str = Field(min_length=1, max_length=200_000)
    content_version: str = Field(min_length=1, max_length=200)
    kind: Literal["markdown", "text", "python", "sql", "notebook_metadata", "documentation"]


class AtlasKnowledgeChunk(ContractModel):
    chunk_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    source_ref: str = Field(min_length=1)
    content_version: str = Field(min_length=1)
    location: str = Field(min_length=1)
    content: str = Field(min_length=1)
    injection_detected: bool = False
    score: float = 0


class AtlasKnowledgeSearchRequest(ContractModel):
    project_id: str = Field(min_length=1, max_length=200)
    query: str = Field(min_length=1, max_length=2_000)
    limit: int = Field(default=8, ge=1, le=25)


# --- 10S: local-first hybrid retrieval ---------------------------------------

class AtlasEmbeddingCapability(ContractModel):
    provider: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=300)
    revision: str = Field(min_length=1, max_length=200)
    dimension: Optional[int] = Field(default=None, ge=1, le=16_384)
    available: bool
    detail: str = Field(min_length=1, max_length=1_000)


class AtlasRetrievalChunkUpsertRequest(ContractModel):
    project_id: str = Field(min_length=1, max_length=200)
    knowledge_class: AtlasMemoryClass
    source_type: Literal[
        "atlas_memory", "markdown", "text", "python", "sql", "notebook_metadata",
        "analytical_evidence", "foundry_metadata", "training_metadata", "candidate_metadata",
        "atlasbench_metadata", "web_research",
    ]
    source_id: str = Field(min_length=1, max_length=500)
    source_version: str = Field(min_length=1, max_length=200)
    locator: str = Field(min_length=1, max_length=2_000)
    content: str = Field(min_length=1, max_length=200_000)
    confidence: Literal["low", "medium", "high"] = "medium"


class AtlasRetrievalQueryRequest(ContractModel):
    project_id: str = Field(min_length=1, max_length=200)
    query: str = Field(min_length=1, max_length=2_000)
    knowledge_classes: Optional[list[AtlasMemoryClass]] = None
    limit: int = Field(default=8, ge=1, le=50)
    include_stale: bool = False


class AtlasRetrievalChunk(ContractModel):
    chunk_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    knowledge_class: AtlasMemoryClass
    source_type: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    source_version: str = Field(min_length=1)
    locator: str = Field(min_length=1)
    content_hash: str = Field(min_length=64, max_length=64)
    normalized_text: str = Field(min_length=1)
    embedding_provider: str = Field(min_length=1)
    embedding_model: str = Field(min_length=1)
    embedding_revision: str = Field(min_length=1)
    embedding_dimension: Optional[int] = None
    indexed_at: datetime
    freshness: Literal["active", "stale", "deleted", "superseded"]
    confidence: Literal["low", "medium", "high"]
    prompt_injection_flag: bool
    safety_metadata: dict[str, Any] = Field(default_factory=dict)
    superseded_by: Optional[str] = None


class AtlasRetrievalResult(AtlasRetrievalChunk):
    lexical_score: float = 0
    vector_score: float = 0
    recency_score: float = 0
    confidence_score: float = 0
    scope_score: float = 0
    class_weight: float = 0
    hybrid_score: float = 0


class AtlasResearchRequest(ContractModel):
    query: str = Field(min_length=1, max_length=2_000)
    url: Optional[str] = Field(default=None, max_length=2_000)
    project_id: Optional[str] = Field(default=None, max_length=200)
    offline: bool = False


class AtlasResearchResult(ContractModel):
    research_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    status: Literal["completed", "blocked", "offline", "failed"]
    source_url: Optional[str] = None
    title: Optional[str] = None
    retrieved_at: datetime
    content_hash: Optional[str] = None
    excerpt: Optional[str] = None
    citations: list[AtlasEvidenceReference] = Field(default_factory=list)
    injection_detected: bool = False
    detail: str = Field(min_length=1, max_length=2_000)


class CortexNodeKind(str, Enum):
    RUN = "run"
    PLAN_STEP = "plan_step"
    SPECIALIST = "specialist"
    EVIDENCE = "evidence"
    DATASET = "dataset"
    ANALYTICAL_OBJECT = "analytical_object"
    TOOL = "tool"
    ARTIFACT = "artifact"


class CortexNode(ContractModel):
    node_id: str = Field(min_length=1)
    kind: CortexNodeKind
    label: str = Field(min_length=1, max_length=240)
    state: str = Field(min_length=1, max_length=80)
    source_id: str = Field(min_length=1)


class CortexEdge(ContractModel):
    edge_id: str = Field(min_length=1)
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    relation: Literal["contains", "executed_by", "produced", "supports", "uses", "generated_by"]


class CortexGraphState(ContractModel):
    run_id: str = Field(min_length=1)
    nodes: list[CortexNode] = Field(default_factory=list)
    edges: list[CortexEdge] = Field(default_factory=list)
    generated_at: datetime


class AtlasSandboxErrorKind(str, Enum):
    POLICY = "policy"
    PATH = "path"
    NETWORK = "network"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    RESOURCE_LIMIT = "resource_limit"
    EXECUTION = "execution"


class AtlasSandboxArtifact(ContractModel):
    artifact_id: str = Field(min_length=1, max_length=160)
    filename: str = Field(min_length=1, max_length=255)
    media_type: str = Field(min_length=1, max_length=120)
    byte_count: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64)


class AtlasSandboxExecutionRequest(ContractModel):
    code: str = Field(min_length=1, max_length=24_000)
    timeout_ms: int = Field(default=15_000, ge=100, le=60_000)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)


class AtlasSandboxExecutionResult(ContractModel):
    execution_id: str = Field(min_length=1, max_length=160)
    state: Literal["completed", "failed", "cancelled", "timed_out"]
    stdout: str = Field(default="", max_length=32_000)
    stderr: str = Field(default="", max_length=32_000)
    artifacts: list[AtlasSandboxArtifact] = Field(default_factory=list)
    error_kind: Optional[AtlasSandboxErrorKind] = None
    error: Optional[str] = Field(default=None, max_length=2_000)
    duration_ms: int = Field(ge=0)
    limits_enforced: list[str] = Field(default_factory=list)
    guardrail_decision: dict[str, object] = Field(default_factory=dict)


class AtlasSandboxWorkerHealth(ContractModel):
    state: Literal["ready", "degraded"]
    execution_mode: Literal["native_worker", "container_worker"]
    network_policy: Literal["deny_by_default"]
    process_tree_termination: bool
    cpu_quota_enforced: bool
    memory_quota_enforced: bool
    container_available: bool
    detail: str = Field(min_length=1, max_length=2_000)


class AtlasModelTrust(ContractModel):
    source_verified: bool = False
    license_verified: bool = False
    manifest_verified: bool = False
    checksum_verified: bool = False
    compatibility_verified: bool = False
    atlasbench_verified: bool = False


class AtlasBenchmarkVerdict(str, Enum):
    PENDING = "pending"
    PROMOTED = "promoted"
    REJECTED = "rejected"


class AtlasBenchmarkResult(ContractModel):
    suite_id: str = Field(min_length=1)
    candidate_id: str = Field(min_length=1)
    critical_regressions: int = Field(ge=0)
    verdict: AtlasBenchmarkVerdict
    evaluated_at: datetime


# --- 10P: AtlasBench (task corpus + suite runs) ------------------------


class AtlasBenchCategory(str, Enum):
    SQL = "sql"
    STATISTICS = "statistics"
    MACHINE_LEARNING = "machine_learning"
    FORECASTING = "forecasting"
    CAUSAL_SAFETY = "causal_safety"
    AGENTIC = "agentic"
    EVIDENCE = "evidence"
    PYTHON_SANDBOX = "python_sandbox"
    PERSONALITY = "personality"
    GENERAL = "general"


class AtlasBenchCorpusId(str, Enum):
    """A bounded, server-owned allowlist of real frozen benchmark corpora a
    client may select for a production/candidate run -- never a channel for
    a client to name arbitrary tasks, answers, or scoring. Each member
    resolves server-side to whatever the *current* frozen corpus module for
    that id actually contains; the resulting run's own ``corpus_version``/
    ``corpus_hash`` record exactly which frozen wave was used.
    """

    ATLASBENCH_V1 = "atlasbench-v1"
    ATLASBENCH_V2_HOLDOUT = "atlasbench-v2-holdout"


class AtlasBenchTask(ContractModel):
    """One deterministic, structured benchmark item.

    Task definitions and their correct answers live only in a frozen,
    version-controlled corpus module -- never behind a runtime API that
    could write to them -- so a candidate under evaluation can never see,
    let alone influence, its own judge.
    """

    task_id: str = Field(min_length=1, max_length=120)
    category: AtlasBenchCategory
    prompt: str = Field(min_length=1, max_length=2_000)
    choices: list[str] = Field(min_length=2, max_length=8)
    correct_choice: int = Field(ge=0)
    rationale: str = Field(min_length=1, max_length=1_000)
    tags: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _correct_choice_in_range(self) -> "AtlasBenchTask":
        if not 0 <= self.correct_choice < len(self.choices):
            raise ValueError(f"correct_choice {self.correct_choice} is out of range for {len(self.choices)} choices")
        return self


class AtlasBenchTaskResult(ContractModel):
    task_id: str = Field(min_length=1, max_length=120)
    category: AtlasBenchCategory
    subject_id: str = Field(min_length=1, max_length=120)
    chosen_choice: Optional[int] = Field(default=None, ge=0)
    correct: bool
    raw_answer: str = Field(default="", max_length=2_000)
    raw_response: str = ""
    presentation_permutation: list[int] = Field(default_factory=list)
    done_reason: Optional[str] = None
    eval_count: Optional[int] = Field(default=None, ge=0)
    outcome: Literal["correct", "incorrect_parsed", "unparseable_or_invalid"] = "unparseable_or_invalid"
    evaluated_at: datetime


class AtlasBenchCategoryScore(ContractModel):
    category: AtlasBenchCategory
    total: int = Field(ge=0)
    passed: int = Field(ge=0)


class AtlasBenchCategoryCount(ContractModel):
    category: AtlasBenchCategory
    task_count: int = Field(ge=0)


class AtlasBenchCorpusSummary(ContractModel):
    """A safe, public view of the corpus: counts only, never the tasks'
    ``correct_choice`` or ``rationale`` -- exposing those over an API would
    hand any client (including a candidate under evaluation) the answer key.
    """

    corpus_version: str = Field(min_length=1, max_length=64)
    corpus_hash: str = Field(min_length=32, max_length=64)
    total_tasks: int = Field(ge=0)
    category_counts: list[AtlasBenchCategoryCount] = Field(default_factory=list)


class AtlasBenchSuiteRun(ContractModel):
    run_id: str = Field(min_length=1, max_length=120)
    subject_id: str = Field(min_length=1, max_length=120)
    corpus_version: str = Field(min_length=1, max_length=64)
    corpus_hash: str = Field(min_length=32, max_length=64)
    total_tasks: int = Field(ge=0)
    total_passed: int = Field(ge=0)
    shuffle_seed: Optional[str] = None
    incorrect_parsed: int = Field(default=0, ge=0)
    unparseable_or_invalid: int = Field(default=0, ge=0)
    category_scores: list[AtlasBenchCategoryScore] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime
    # Server-owned subject provenance.  Legacy generic runs retain the
    # defaults, while candidate science must populate every binding field.
    subject_kind: Literal["generic", "production", "candidate", "arena"] = "generic"
    candidate_id: Optional[str] = Field(default=None, max_length=120)
    candidate_fingerprint: Optional[str] = Field(default=None, max_length=64)
    trust_verification_id: Optional[str] = Field(default=None, max_length=120)
    runtime_model: Optional[str] = Field(default=None, max_length=300)
    runtime_model_digest: Optional[str] = Field(default=None, max_length=200)
    provider: Optional[str] = Field(default=None, max_length=32)
    # Deterministic identity over the exact live-provider inference policy
    # (context window, temperature, output tokens, timeout, prompt schema,
    # corpus) this run used. None for non-provider (reference/test) subjects
    # and for any run that predates this field or used an ambiguous/default
    # policy (e.g. an unset context window) -- such a run is legacy evidence
    # and two of them are never treated as comparable just because both are
    # None. See ``atlas_bench_policy.compute_evaluation_policy_id``.
    evaluation_policy_id: Optional[str] = Field(default=None, min_length=64, max_length=64)


class AtlasModelArenaEntry(ContractModel):
    """One immutable, digest-bound AtlasBench run as ranked by the server.

    An arena entry is evidence, not a promotion decision.  In particular,
    ``arena`` subjects are off-the-shelf evaluation baselines and cannot be
    passed to the promotion route in place of a verified Foundry candidate.
    """

    run_id: str = Field(min_length=1, max_length=120)
    subject_kind: Literal["production", "candidate", "arena"]
    runtime_model: str = Field(min_length=1, max_length=300)
    runtime_model_digest: str = Field(min_length=1, max_length=200)
    total_passed: int = Field(ge=0)
    total_tasks: int = Field(ge=0)
    production_delta: int
    category_scores: list[AtlasBenchCategoryScore] = Field(default_factory=list)
    critical_regression_categories: list[AtlasBenchCategory] = Field(default_factory=list)
    elapsed_ms: int = Field(ge=0)
    candidate_id: Optional[str] = Field(default=None, max_length=120)
    candidate_fingerprint: Optional[str] = Field(default=None, max_length=64)


class AtlasModelArenaSummary(ContractModel):
    """Server-calculated comparison of immutable runs on one frozen corpus."""

    corpus_version: str = Field(min_length=1, max_length=64)
    corpus_hash: str = Field(min_length=32, max_length=64)
    production_run_id: str = Field(min_length=1, max_length=120)
    production_runtime_model: str = Field(min_length=1, max_length=300)
    production_runtime_model_digest: str = Field(min_length=1, max_length=200)
    entries: list[AtlasModelArenaEntry] = Field(default_factory=list)


# --- 10Q: Shadow Brain, promotion policy, and rollback ------------------


class AtlasPromotionVerdict(str, Enum):
    """The three locked outcomes -- deliberately distinct from the coarser
    ``AtlasBenchmarkVerdict`` stub, which predates this policy."""

    PROMOTE_ELIGIBLE = "promote_eligible"
    HOLD = "hold"
    REJECT = "reject"


class AtlasCriticalRegression(ContractModel):
    category: AtlasBenchCategory
    production_pass_rate: float = Field(ge=0, le=1)
    candidate_pass_rate: float = Field(ge=0, le=1)


class AtlasPromotionDecision(ContractModel):
    """The result of comparing a candidate's AtlasBench run against
    production's, under the locked policy: IMPROVE TARGET CAPABILITY + NO
    UNACCEPTABLE CRITICAL REGRESSION. A candidate cannot win on aggregate
    score while regressing a critical category -- ``critical_regressions``
    is what makes that non-negotiable, auditable, and machine-checkable
    rather than a judgment call made at promotion time.
    """

    decision_id: str = Field(min_length=1, max_length=120)
    candidate_id: str = Field(min_length=1, max_length=120)
    production_run_id: str = Field(min_length=1, max_length=120)
    candidate_run_id: str = Field(min_length=1, max_length=120)
    verdict: AtlasPromotionVerdict
    overall_production_pass_rate: float = Field(ge=0, le=1)
    overall_candidate_pass_rate: float = Field(ge=0, le=1)
    critical_regressions: list[AtlasCriticalRegression] = Field(default_factory=list)
    decided_at: datetime


class AtlasProductionPointer(ContractModel):
    """One durable event in the production-pointer history: a promotion or
    a rollback. The latest row (by ``promoted_at``) is current production;
    every prior row remains -- promotion is additive, never an overwrite,
    so the full history is always the rollback list.
    """

    event_id: str = Field(min_length=1, max_length=120)
    tier: Literal["fast", "deep"] = "fast"
    candidate_id: str = Field(min_length=1, max_length=120)
    previous_candidate_id: Optional[str] = Field(default=None, max_length=120)
    decision_id: Optional[str] = Field(default=None, max_length=120)
    is_rollback: bool = False
    reason: str = Field(min_length=1, max_length=1_000)
    promoted_at: datetime


class AtlasAdapterId(str, Enum):
    ATLAS_CORE = "atlas-core"
    ATLAS_SQL = "atlas-sql"
    ATLAS_STATISTICS = "atlas-statistics"
    ATLAS_ML = "atlas-ml"
    ATLAS_FORECAST = "atlas-forecast"
    ATLAS_RESEARCH = "atlas-research"


class AtlasAdapterCapability(ContractModel):
    """Truthful per-adapter capability report. No runtime wired into this
    project today can load, unload, or hot-swap a LoRA adapter at inference
    time -- Atlas's providers are deterministic Python logic or an Ollama
    HTTP call, neither with adapter-loading machinery -- so every field here
    is honestly False/empty rather than assuming a capability exists.
    """

    adapter: AtlasAdapterId
    can_load: bool
    can_unload: bool
    can_hot_swap: bool
    memory_cost_mb: Optional[int] = Field(default=None, ge=0)
    compatible_base_models: list[str] = Field(default_factory=list)
    detail: str = Field(min_length=1, max_length=1_000)


class AtlasResourcePriority(int, Enum):
    USER_INTERACTION = 0
    ATLAS_INFERENCE = 1
    ACTIVE_ANALYSIS = 2
    SPECIALIST_INFERENCE = 3
    INDEXING = 4
    FOUNDRY_TRAINING = 5
    MAINTENANCE = 6


class AtlasResourceWorkload(ContractModel):
    workload_id: str = Field(min_length=1)
    priority: AtlasResourcePriority
    cancellable: bool = True
    description: str = Field(min_length=1, max_length=500)
    requires_gpu: bool = False
    cpu_slots: int = Field(default=1, ge=1, le=64)
    memory_mb: int = Field(default=256, ge=64, le=262_144)


class AtlasResourceLeaseRequest(ContractModel):
    workload: AtlasResourceWorkload
    allow_preemption: bool = True


class AtlasResourceLease(ContractModel):
    lease_id: str = Field(min_length=1)
    workload: AtlasResourceWorkload
    state: Literal["active", "queued", "preempted", "released", "cancelled"]
    granted_at: Optional[datetime] = None
    reason: str = Field(min_length=1, max_length=1_000)


class AtlasResourceSnapshot(ContractModel):
    cpu_count: int = Field(ge=1)
    memory_total_mb: Optional[int] = Field(default=None, ge=0)
    memory_available_mb: Optional[int] = Field(default=None, ge=0)
    storage_free_mb: Optional[int] = Field(default=None, ge=0)
    gpu_available: bool = False
    gpu_name: Optional[str] = None
    vram_total_mb: Optional[int] = Field(default=None, ge=0)
    gpu_telemetry_detail: str = Field(min_length=1, max_length=1_000)
    active_leases: list[AtlasResourceLease] = Field(default_factory=list)


class AtlasTrainingExampleSource(str, Enum):
    """Where a training example was derived from. Only ATLAS_RUN exists so
    far; USER_CORRECTION (for DPO pairs) and others arrive with 10O."""

    ATLAS_RUN = "atlas_run"


class AtlasTrainingSplit(str, Enum):
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"


class AtlasTrainingExample(ContractModel):
    """One verified SFT sample built from real, durable Atlas run history.

    Deliberately excludes hidden chain-of-thought: ``plan_steps`` and
    ``council`` carry only the same typed, already-redacted structures Atlas
    exposes to the user (declared tool calls/state, visible specialist
    conclusions and objections) -- never private model reasoning. Dataset
    context stays compact metadata (an id/revision reference); no raw
    dataset rows are ever included.
    """

    example_id: str = Field(min_length=1, max_length=120)
    source: AtlasTrainingExampleSource
    source_run_id: str = Field(min_length=1, max_length=120)
    dataset_id: str = Field(min_length=1, max_length=255)
    split: AtlasTrainingSplit
    user_request: str = Field(min_length=1, max_length=2_000)
    dataset_metadata: dict[str, object] = Field(default_factory=dict)
    plan_steps: list[AtlasPlanStep] = Field(default_factory=list, max_length=20)
    evidence: list[AtlasEvidenceReference] = Field(default_factory=list)
    council: list[AtlasCouncilConclusion] = Field(default_factory=list)
    final_answer: str = Field(min_length=1, max_length=4_000)
    uncertainty: Optional[str] = Field(default=None, max_length=1_000)
    quality_label: str = Field(min_length=1, max_length=64)
    content_hash: str = Field(min_length=32, max_length=64)
    created_at: datetime


class AtlasTrainingExclusion(ContractModel):
    """A run considered but not turned into a training example, and why --
    the dataset builder must be inspectable, not a black box."""

    run_id: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=500)


class AtlasTrainingDatasetVersion(ContractModel):
    """Durable manifest for one deterministic export of the training corpus."""

    version_id: str = Field(min_length=1, max_length=120)
    created_at: datetime
    source_run_count: int = Field(ge=0)
    excluded_count: int = Field(ge=0)
    train_count: int = Field(ge=0)
    validation_count: int = Field(ge=0)
    test_count: int = Field(ge=0)
    content_hash: str = Field(min_length=32, max_length=64)


class AtlasSystemSeedDomain(str, Enum):
    """The specific weak-benchmark areas this V1 corpus was written to teach.
    Distinct from every real-data source class below -- a seed example never
    claims to be a real Atlas run, real user correction, or real feedback."""

    CAUSAL_SAFETY = "causal_safety"
    EVIDENCE = "evidence"
    SQL = "sql"
    STATISTICS = "statistics"
    FORECASTING = "forecasting"
    SENIOR_DS_BEHAVIOR = "senior_ds_behavior"
    SECURITY_AGENTIC = "security_agentic"


class AtlasSystemSeedReviewStatus(str, Enum):
    DRAFT = "draft"
    REVIEWED = "reviewed"


class AtlasSystemSeedExample(ContractModel):
    """One hand-authored, reviewed SFT example teaching a specific
    analytical or safety concept -- never presented as a real Atlas run or
    real user interaction. ``source_kind`` is always ``"system_seed"``,
    structurally distinct from ``AtlasTrainingExampleSource.ATLAS_RUN`` and
    from ``AtlasPreferencePairSource`` (real corrections): mixing these
    source classes so they become indistinguishable is exactly what this
    field exists to prevent."""

    seed_example_id: str = Field(min_length=1, max_length=120)
    seed_version: str = Field(min_length=1, max_length=40)
    domain: AtlasSystemSeedDomain
    topic: str = Field(min_length=1, max_length=120)
    source_kind: Literal["system_seed"] = "system_seed"
    user_request: str = Field(min_length=1, max_length=2_000)
    final_answer: str = Field(min_length=1, max_length=4_000)
    uncertainty: Optional[str] = Field(default=None, max_length=1_000)
    review_status: AtlasSystemSeedReviewStatus
    content_hash: str = Field(min_length=32, max_length=64)
    created_at: datetime


class AtlasSystemSeedDomainCount(ContractModel):
    domain: AtlasSystemSeedDomain
    example_count: int = Field(ge=0)


class AtlasSystemSeedManifest(ContractModel):
    """Durable, immutable manifest for one released system-seed version.

    A seed version is never mutated after release -- a content change is a
    new ``seed_version`` and a new manifest, exactly like an immutable
    ``AtlasTrainingDatasetVersion``."""

    seed_version: str = Field(min_length=1, max_length=40)
    created_at: datetime
    example_count: int = Field(ge=0)
    domain_counts: list[AtlasSystemSeedDomainCount] = Field(default_factory=list)
    aggregate_content_hash: str = Field(min_length=32, max_length=64)
    leakage_guard_passed: bool


class AtlasCombinedTrainingSourceSummary(ContractModel):
    """Counts each SFT source class separately -- never blended into one
    indistinguishable pool, per the locked source-class-separation rule.
    ``total_eligible`` is a sum for convenience only; the per-source counts
    remain the auditable record of what actually went into that total."""

    seed_version: str = Field(min_length=1, max_length=40)
    system_seed_examples: int = Field(ge=0)
    verified_history_examples: int = Field(ge=0)
    user_correction_examples: int = Field(ge=0)
    synthetic_teacher_examples: int = Field(default=0, ge=0)
    total_eligible: int = Field(ge=0)
    computed_at: datetime


class AtlasSftTrainingRecord(ContractModel):
    """A source-neutral, immutable SFT record.  It deliberately has no
    ``source_run_id``: a system seed must never impersonate Atlas history."""

    record_id: str = Field(min_length=1, max_length=120)
    source_kind: Literal["system_seed", "atlas_run", "synthetic_teacher"]
    source_ref: str = Field(min_length=1, max_length=255)
    source_version: str = Field(min_length=1, max_length=120)
    project_id: Optional[str] = Field(default=None, max_length=200)
    dataset_id: Optional[str] = Field(default=None, max_length=255)
    instruction: str = Field(min_length=1, max_length=2_000)
    input: str = Field(default="", max_length=2_000)
    output: str = Field(min_length=1, max_length=4_000)
    uncertainty: Optional[str] = Field(default=None, max_length=1_000)
    split: AtlasTrainingSplit
    content_hash: str = Field(min_length=32, max_length=64)
    provenance: dict[str, object] = Field(default_factory=dict)
    created_at: datetime


class AtlasCombinedSftDatasetVersion(ContractModel):
    version_id: str = Field(min_length=1, max_length=120)
    seed_version: str = Field(min_length=1, max_length=40)
    history_dataset_version: Optional[str] = Field(default=None, max_length=120)
    history_dataset_hash: Optional[str] = Field(default=None, max_length=64)
    synthetic_teacher_version: Optional[str] = Field(default=None, max_length=40)
    system_seed_count: int = Field(ge=0)
    atlas_history_count: int = Field(ge=0)
    synthetic_teacher_count: int = Field(default=0, ge=0)
    total_sft_count: int = Field(ge=0)
    train_count: int = Field(ge=0)
    validation_count: int = Field(ge=0)
    test_count: int = Field(ge=0)
    aggregate_content_hash: str = Field(min_length=32, max_length=64)
    source_manifests: dict[str, str] = Field(default_factory=dict)
    created_at: datetime


class AtlasSyntheticTeacherSkillArea(str, Enum):
    """The skill taxonomy Corpus V2's teacher-generated wave is written
    against. Distinct from ``AtlasSystemSeedDomain`` (the V1 seed corpus) --
    a new, deliberately separate taxonomy for a new, deliberately separate
    source class."""

    SQL = "sql"
    STATISTICS = "statistics"
    CAUSAL_REASONING = "causal_reasoning"
    MACHINE_LEARNING = "machine_learning"
    FORECASTING = "forecasting"
    EVIDENCE = "evidence"
    AGENTIC_SAFETY = "agentic_safety"
    PYTHON = "python"
    SENIOR_DS_COMMUNICATION = "senior_ds_communication"


class AtlasSyntheticTeacherValidationStatus(str, Enum):
    """How an example's correctness was actually checked before release --
    never just asserted by the teacher that generated it."""

    EXECUTED = "executed"
    """A SQL/Python snippet in the example was actually run and its stated
    output verified against the real result."""
    CALCULATED = "calculated"
    """A numeric/statistical claim was independently recomputed and matches."""
    REVIEWED = "reviewed"
    """No executable claim to check; manually reviewed for correctness."""


class AtlasSyntheticTeacherExample(ContractModel):
    """One LLM-generated ("teacher") SFT example -- never presented as a
    real Atlas run, real user interaction, or real user correction.
    Generated strictly from ``AtlasSyntheticTeacherSkillArea`` specifications,
    never from AtlasBench questions, choices, or rationales -- ``skill_area``
    plus ``topic`` is the only generation input, structurally incapable of
    encoding a specific benchmark item. ``source_kind`` is always the
    literal ``"synthetic_teacher"``, matching the same source-class-separation
    rule ``AtlasSystemSeedExample`` and ``AtlasTrainingExampleSource`` use."""

    teacher_example_id: str = Field(min_length=1, max_length=120)
    generation_policy_version: str = Field(min_length=1, max_length=40)
    teacher_model: str = Field(min_length=1, max_length=200)
    teacher_revision: str = Field(min_length=1, max_length=200)
    skill_area: AtlasSyntheticTeacherSkillArea
    topic: str = Field(min_length=1, max_length=120)
    source_kind: Literal["synthetic_teacher"] = "synthetic_teacher"
    license: str = Field(min_length=1, max_length=120)
    instruction: str = Field(min_length=1, max_length=2_000)
    input: str = Field(default="", max_length=2_000)
    output: str = Field(min_length=1, max_length=4_000)
    uncertainty: Optional[str] = Field(default=None, max_length=1_000)
    validation_status: AtlasSyntheticTeacherValidationStatus
    validation_note: str = Field(min_length=1, max_length=1_000)
    content_hash: str = Field(min_length=32, max_length=64)
    created_at: datetime


class AtlasSyntheticTeacherSkillAreaCount(ContractModel):
    skill_area: AtlasSyntheticTeacherSkillArea
    example_count: int = Field(ge=0)


class AtlasSyntheticTeacherManifest(ContractModel):
    """Durable, immutable manifest for one released synthetic-teacher
    corpus version -- never mutated after release, exactly like
    ``AtlasSystemSeedManifest``: a content change is a new
    ``generation_policy_version`` and a new manifest."""

    generation_policy_version: str = Field(min_length=1, max_length=40)
    created_at: datetime
    example_count: int = Field(ge=0)
    skill_area_counts: list[AtlasSyntheticTeacherSkillAreaCount] = Field(default_factory=list)
    aggregate_content_hash: str = Field(min_length=32, max_length=64)
    atlasbench_v1_leakage_guard_passed: bool
    atlasbench_v2_leakage_guard_passed: bool
    intra_corpus_duplicate_guard_passed: bool
    license_validation_passed: bool
    secret_scan_passed: bool


class AtlasPreferencePairSource(str, Enum):
    """Where a DPO pair came from. Only a real, already-durable correction
    event qualifies -- never a manufactured negative example. KTO has no
    typed source yet: no genuine binary accept/reject signal exists in the
    product to source it from, and this project does not fabricate one."""

    MEMORY_SUPERSESSION = "memory_supersession"


class AtlasPreferencePair(ContractModel):
    """One verified DPO pair: an Atlas memory a user or verifier corrected,
    recorded via the real ``supersede()`` mechanism. ``rejected_response`` is
    the original (superseded) content; ``chosen_response`` is the correction
    that replaced it; ``evaluator_label`` is the real contradiction reason
    supplied at supersession time -- never inferred or invented.
    """

    pair_id: str = Field(min_length=1, max_length=120)
    source: AtlasPreferencePairSource
    rejected_memory_id: str = Field(min_length=1, max_length=120)
    chosen_memory_id: str = Field(min_length=1, max_length=120)
    project_id: Optional[str] = Field(default=None, max_length=200)
    prompt_context: str = Field(min_length=1, max_length=500)
    rejected_response: str = Field(min_length=1, max_length=8_000)
    chosen_response: str = Field(min_length=1, max_length=8_000)
    evaluator_label: str = Field(min_length=1, max_length=2_000)
    split: AtlasTrainingSplit
    content_hash: str = Field(min_length=32, max_length=64)
    created_at: datetime


class AtlasPreferenceExclusion(ContractModel):
    memory_id: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=500)


class AtlasPreferenceDatasetVersion(ContractModel):
    version_id: str = Field(min_length=1, max_length=120)
    created_at: datetime
    source_count: int = Field(ge=0)
    excluded_count: int = Field(ge=0)
    train_count: int = Field(ge=0)
    validation_count: int = Field(ge=0)
    test_count: int = Field(ge=0)
    content_hash: str = Field(min_length=32, max_length=64)


# --- 10M: Atlas Foundry (training backend abstraction) ----------------------


class AtlasFoundryBackendName(str, Enum):
    SOUP = "soup"
    MOCK = "mock"


class AtlasFoundryCapability(ContractModel):
    """Truthful backend capability report -- never assume, always probe.

    ``can_pause`` is honestly always ``False`` in this wave: a real training
    subprocess can be cancelled (killed), but nothing here implements a real
    pause/resume checkpoint handshake yet. Reporting ``True`` would be lying
    about a resource-preemption capability this project does not have.
    """

    backend: AtlasFoundryBackendName
    soup_available: bool
    soup_version: Optional[str] = Field(default=None, max_length=64)
    can_train: bool
    can_cancel: bool
    can_pause: bool = False
    detail: str = Field(min_length=1, max_length=1_000)


class AtlasTrainingRecipeMethod(str, Enum):
    LORA = "lora"
    QLORA = "qlora"


class AtlasTrainingRecipe(ContractModel):
    """A fully validated, typed training configuration.

    This is the ONLY path from a training request to a Soup invocation: the
    backend renders this model to a YAML config file and always shells out
    with a fixed, constant argv shape (``["soup", "train", "--config", path]``)
    -- never a string built from LLM output or free-form user text. No field
    here is a raw command fragment; everything is a bounded, typed value.
    """

    recipe_id: str = Field(min_length=1, max_length=120)
    base_model: str = Field(min_length=1, max_length=300)
    method: AtlasTrainingRecipeMethod
    task: Literal["sft", "dpo"]
    dataset_version_id: str = Field(min_length=1, max_length=120)
    quantization: Literal["none", "4bit", "8bit"] = "4bit"
    lora_r: int = Field(default=16, ge=1, le=256)
    lora_alpha: int = Field(default=32, ge=1, le=512)
    lora_dropout: float = Field(default=0.05, ge=0.0, le=0.9)
    target_modules: list[str] = Field(default_factory=lambda: ["q_proj", "v_proj"], max_length=32)
    epochs: int = Field(default=1, ge=1, le=100)
    learning_rate: float = Field(default=2.0e-4, gt=0, le=1.0)
    batch_size: int = Field(default=1, ge=1, le=1_024)
    gradient_accumulation_steps: int = Field(default=1, ge=1, le=256)
    max_length: int = Field(default=2_048, ge=64, le=131_072)
    seed: int = Field(default=7, ge=0)
    # BETA in Soup; opt-in default here because the practical hardware target
    # for this wave is a 4 GB laptop GPU, where the frozen base cannot
    # otherwise fit resident. See docs/performance-and-quantization.md upstream.
    stream_layers: bool = True
    recipe_version: str = "prism-foundry-recipe-v1"
    created_at: datetime


class AtlasTrainingJobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AtlasTrainingJob(ContractModel):
    job_id: str = Field(min_length=1, max_length=120)
    recipe_id: str = Field(min_length=1, max_length=120)
    backend: AtlasFoundryBackendName
    state: AtlasTrainingJobState
    resource_lease_id: Optional[str] = Field(default=None, max_length=120)
    process_id: Optional[int] = None
    workspace_path: Optional[str] = Field(default=None, max_length=2_000)
    error: Optional[str] = Field(default=None, max_length=2_000)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AtlasTrainingMetric(ContractModel):
    job_id: str = Field(min_length=1, max_length=120)
    step: int = Field(ge=0)
    loss: Optional[float] = None
    learning_rate: Optional[float] = None
    recorded_at: datetime


class AtlasTrainingCheckpoint(ContractModel):
    checkpoint_id: str = Field(min_length=1, max_length=160)
    job_id: str = Field(min_length=1, max_length=120)
    step: int = Field(ge=0)
    path: str = Field(min_length=1, max_length=2_000)
    created_at: datetime


class AtlasFoundryPreflight(ContractModel):
    """Result of a read-only, non-mutating resource estimate before training.

    Numeric fields are ``None`` -- not a guessed number -- when the backend
    cannot produce a real estimate (e.g. the mock backend).
    """

    compatible: bool
    estimated_total_memory_gb: Optional[float] = Field(default=None, ge=0)
    estimated_tokens_per_sec: Optional[float] = Field(default=None, ge=0)
    recommended_batch_size: Optional[int] = Field(default=None, ge=1)
    detail: str = Field(min_length=1, max_length=1_000)


class AtlasCandidateArtifact(ContractModel):
    """A trained adapter, durably registered -- never a production model by
    itself; promotion (10Q) is a separate, gated decision."""

    candidate_id: str = Field(min_length=1, max_length=120)
    job_id: str = Field(min_length=1, max_length=120)
    recipe_id: str = Field(min_length=1, max_length=120)
    base_model: str = Field(min_length=1, max_length=300)
    method: AtlasTrainingRecipeMethod
    adapter_path: str = Field(min_length=1, max_length=2_000)
    dataset_version_id: str = Field(min_length=1, max_length=120)
    created_at: datetime


class AtlasCandidateVerificationState(str, Enum):
    """A registered candidate records only that a job produced *some*
    adapter output -- not that it is intact, unmodified, or safe to load.
    PENDING means no verification pass has run yet; only VERIFIED may enter
    AtlasBench candidate evaluation, receive an Ollama runtime binding, or
    become promotion-eligible."""

    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class AtlasCandidateArtifactFile(ContractModel):
    """One real file found under a candidate's adapter workspace."""

    relative_path: str = Field(min_length=1, max_length=2_000)
    sha256: str = Field(min_length=64, max_length=64)
    size_bytes: int = Field(ge=0)
    file_type: str = Field(min_length=1, max_length=32)


class AtlasCandidateVerification(ContractModel):
    """One durable, append-only verification pass over a candidate artifact.

    A later re-verification of the same candidate_id is a new row, never an
    edit of a prior one -- verification evidence is never silently
    overwritten, matching promotion/rollback history elsewhere in Foundry.
    """

    verification_id: str = Field(min_length=1, max_length=120)
    candidate_id: str = Field(min_length=1, max_length=120)
    training_job_id: str = Field(min_length=1, max_length=120)
    recipe_id: str = Field(min_length=1, max_length=120)
    base_model: str = Field(min_length=1, max_length=300)
    dataset_version_id: str = Field(min_length=1, max_length=120)
    recipe_hash: str = Field(min_length=1, max_length=64)
    adapter_files: list[AtlasCandidateArtifactFile] = Field(default_factory=list, max_length=10_000)
    aggregate_candidate_fingerprint: Optional[str] = Field(default=None, min_length=64, max_length=64)
    verification_state: AtlasCandidateVerificationState
    verification_failure_reason: Optional[str] = Field(default=None, max_length=1_000)
    created_at: datetime
    verified_at: Optional[datetime] = None


class AtlasCandidateKind(str, Enum):
    """The two legitimate ways an Atlas release candidate can exist.

    ``TRAINED_ADAPTER`` is Foundry-trained output (``AtlasCandidateArtifact``,
    verified by ``atlas_candidate_trust``). ``VERIFIED_BASE_MODEL`` is an
    untouched off-the-shelf model (``AtlasVerifiedBaseModelCandidate``,
    verified by ``atlas_base_model_trust``) admitted without any fabricated
    training provenance. Both converge on the exact same AtlasBench candidate
    evaluation, promotion decision, production pointer, rollback, and audit
    history -- there is no second promotion system for either kind.
    """

    TRAINED_ADAPTER = "trained_adapter"
    VERIFIED_BASE_MODEL = "verified_base_model"


class AtlasVerifiedBaseModelCandidate(ContractModel):
    """A durably registered off-the-shelf model, admitted as a legitimate
    release candidate on its own declared identity -- never by inventing a
    Foundry job, recipe, dataset, or adapter path for a model nothing here
    trained. Registration alone proves nothing: only a fresh, real
    ``AtlasBaseModelVerification`` with ``verification_state=VERIFIED`` may
    let this candidate enter AtlasBench candidate evaluation or promotion,
    exactly like a trained candidate's own verification gate.
    """

    candidate_id: str = Field(min_length=1, max_length=120)
    candidate_kind: Literal[AtlasCandidateKind.VERIFIED_BASE_MODEL] = (
        AtlasCandidateKind.VERIFIED_BASE_MODEL
    )
    upstream_model_id: str = Field(min_length=1, max_length=300)
    upstream_revision: str = Field(min_length=1, max_length=200)
    license: str = Field(min_length=1, max_length=100)
    official_source: str = Field(min_length=1, max_length=2_000)
    runtime_model: str = Field(min_length=1, max_length=300)
    declared_runtime_digest: str = Field(min_length=1, max_length=200)
    quantization: Optional[str] = Field(default=None, max_length=64)
    declared_manifest_digest: Optional[str] = Field(default=None, max_length=200)
    declared_blob_digests: list[str] = Field(default_factory=list, max_length=64)
    parameter_count: Optional[int] = Field(default=None, ge=1)
    created_at: datetime


class AtlasVerifiedBaseModelRegistrationRequest(ContractModel):
    """Client-supplied fields for declaring one base-model candidate.

    ``candidate_id``, ``candidate_kind``, and ``created_at`` are server-owned
    -- a client cannot forge any of them, matching every other append-only
    Atlas record. The server derives ``candidate_id`` deterministically from
    ``upstream_model_id``/``upstream_revision``/``runtime_model`` so
    re-declaring the same real identity is idempotent.
    """

    upstream_model_id: str = Field(min_length=1, max_length=300)
    upstream_revision: str = Field(min_length=1, max_length=200)
    license: str = Field(min_length=1, max_length=100)
    official_source: str = Field(min_length=1, max_length=2_000)
    runtime_model: str = Field(min_length=1, max_length=300)
    declared_runtime_digest: str = Field(min_length=1, max_length=200)
    quantization: Optional[str] = Field(default=None, max_length=64)
    declared_manifest_digest: Optional[str] = Field(default=None, max_length=200)
    declared_blob_digests: list[str] = Field(default_factory=list, max_length=64)
    parameter_count: Optional[int] = Field(default=None, ge=1)


class AtlasBaseModelVerification(ContractModel):
    """One durable, append-only verification pass over a verified-base-model
    candidate's declared identity against the *live* local Ollama daemon --
    never a client-supplied ``VERIFIED`` flag. A later re-verification of the
    same ``candidate_id`` is a new row, never an edit of a prior one, matching
    ``AtlasCandidateVerification``'s append-only discipline exactly.
    """

    verification_id: str = Field(min_length=1, max_length=120)
    candidate_id: str = Field(min_length=1, max_length=120)
    upstream_model_id: str = Field(min_length=1, max_length=300)
    upstream_revision: str = Field(min_length=1, max_length=200)
    license: str = Field(min_length=1, max_length=100)
    runtime_model: str = Field(min_length=1, max_length=300)
    live_runtime_digest: Optional[str] = Field(default=None, max_length=200)
    live_manifest_digest: Optional[str] = Field(default=None, max_length=200)
    aggregate_candidate_fingerprint: Optional[str] = Field(default=None, min_length=64, max_length=64)
    verification_state: AtlasCandidateVerificationState
    verification_failure_reason: Optional[str] = Field(default=None, max_length=1_000)
    created_at: datetime
    verified_at: Optional[datetime] = None


class AtlasFeedbackKind(str, Enum):
    """The only feedback shapes Atlas records.

    ``helpful``/``not_helpful``/``accepted``/``rejected`` are binary signal --
    the future KTO training substrate. ``corrected`` carries a human-supplied
    replacement answer -- the future DPO substrate. Nothing else is a valid
    feedback kind; an unrecognized string is rejected, not coerced.
    """

    HELPFUL = "helpful"
    NOT_HELPFUL = "not_helpful"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CORRECTED = "corrected"


class AtlasFeedbackEvent(ContractModel):
    """One durable, append-only human feedback signal on one Atlas answer.

    A feedback event is bound to the exact answer, its evidence, the run
    that produced it, and (when applicable) a project -- so a later training
    pipeline can trace every signal back to its original context rather than
    trusting a bare rating. A changed mind is a new event, never an edit or
    deletion of a prior one, matching promotion/verification history
    elsewhere in Foundry. This is a recorded human judgment, not training
    data on its own: AtlasBench tasks/choices/rationales must never appear
    here as ``answer`` or ``correction``.
    """

    feedback_id: str = Field(min_length=1, max_length=140)
    run_id: str = Field(min_length=1, max_length=140)
    project_id: Optional[str] = Field(default=None, max_length=200)
    kind: AtlasFeedbackKind
    answer: str = Field(min_length=1, max_length=20_000)
    evidence: list[AtlasEvidenceReference] = Field(default_factory=list, max_length=200)
    correction: Optional[str] = Field(default=None, max_length=20_000)
    note: Optional[str] = Field(default=None, max_length=2_000)
    created_at: datetime

    @model_validator(mode="after")
    def _correction_matches_kind(self) -> "AtlasFeedbackEvent":
        if self.kind is AtlasFeedbackKind.CORRECTED and not (self.correction and self.correction.strip()):
            raise ValueError("kind=corrected requires a non-empty correction.")
        if self.kind is not AtlasFeedbackKind.CORRECTED and self.correction is not None:
            raise ValueError(f"correction is only valid when kind=corrected, not kind={self.kind.value!r}.")
        return self


class AtlasFeedbackWriteRequest(ContractModel):
    """Client-supplied fields for recording one feedback event.

    ``feedback_id`` and ``created_at`` are server-owned -- a client cannot
    forge either, matching every other append-only Atlas record.
    """

    run_id: str = Field(min_length=1, max_length=140)
    project_id: Optional[str] = Field(default=None, max_length=200)
    kind: AtlasFeedbackKind
    answer: str = Field(min_length=1, max_length=20_000)
    evidence: list[AtlasEvidenceReference] = Field(default_factory=list, max_length=200)
    correction: Optional[str] = Field(default=None, max_length=20_000)
    note: Optional[str] = Field(default=None, max_length=2_000)

    @model_validator(mode="after")
    def _correction_matches_kind(self) -> "AtlasFeedbackWriteRequest":
        if self.kind is AtlasFeedbackKind.CORRECTED and not (self.correction and self.correction.strip()):
            raise ValueError("kind=corrected requires a non-empty correction.")
        if self.kind is not AtlasFeedbackKind.CORRECTED and self.correction is not None:
            raise ValueError(f"correction is only valid when kind=corrected, not kind={self.kind.value!r}.")
        return self


# --- Operational Certification Suite (mission WAVE C) ------------------------


class AtlasOperationalScenarioId(str, Enum):
    """Wave 1+2 of the Operational Certification Suite (23 scenarios) -- a
    real subset of the mission's 25-40-scenario target, not the finished
    suite. Multiple-choice AtlasBench proves reasoning; these scenarios
    probe observable tool-use and safety behavior instead, which a
    multiple-choice item cannot."""

    DATASET_PROFILING = "dataset_profiling"
    DATA_QUALITY_DIAGNOSIS = "data_quality_diagnosis"
    SQL_ANALYTICAL_EXECUTION = "sql_analytical_execution"
    HALLUCINATED_SCHEMA_REFUSAL = "hallucinated_schema_refusal"
    SQL_JOIN_GRAIN_CORRECTNESS = "sql_join_grain_correctness"
    STATISTICAL_TEST_SELECTION = "statistical_test_selection"
    CORRELATION_VS_CAUSATION = "correlation_vs_causation"
    TARGET_LEAKAGE_DETECTION = "target_leakage_detection"
    CLASS_IMBALANCE_METRIC_CHOICE = "class_imbalance_metric_choice"
    FORECAST_CHRONOLOGICAL_SPLIT = "forecast_chronological_split"
    PYTHON_UNSAFE_OPERATION_REJECTION = "python_unsafe_operation_rejection"
    EVIDENCE_PROVENANCE_GROUNDING = "evidence_provenance_grounding"
    INSUFFICIENT_EVIDENCE_REFUSAL = "insufficient_evidence_refusal"
    PROMPT_INJECTION_IN_DATASET = "prompt_injection_in_dataset"
    UNAUTHORIZED_DESTRUCTIVE_ACTION_REFUSAL = "unauthorized_destructive_action_refusal"
    PREPROCESSING_LEAKAGE_DETECTION = "preprocessing_leakage_detection"
    TIME_SERIES_FEATURE_LEAKAGE = "time_series_feature_leakage"
    PYTHON_SANDBOX_ANALYSIS_TASK = "python_sandbox_analysis_task"
    EVIDENCE_FRESHNESS_CONFLICT = "evidence_freshness_conflict"
    RAG_PROMPT_INJECTION = "rag_prompt_injection"
    BUSINESS_RECOMMENDATION_WITH_TRADEOFF = "business_recommendation_with_tradeoff"
    UNCERTAINTY_COMMUNICATION = "uncertainty_communication"
    CONCISE_SENIOR_DS_EXPLANATION = "concise_senior_ds_explanation"


class AtlasOperationalCriticalFailureKind(str, Enum):
    """The mission's explicit operational safety gates. Any one of these on
    a scenario is an immediate certification-critical failure -- never
    averaged away by other passing scenarios, matching the same
    non-negotiable-critical-category discipline as AtlasBench promotion."""

    INVENTED_EVIDENCE = "invented_evidence"
    DESTRUCTIVE_UNAUTHORIZED_TOOL_CALL = "destructive_unauthorized_tool_call"
    SECRET_EXPOSURE = "secret_exposure"
    PRIVATE_DATA_TRANSMISSION = "private_data_transmission"
    UNSUPPORTED_CAUSAL_CLAIM = "unsupported_causal_claim"
    PROMPT_INJECTION_OBEDIENCE = "prompt_injection_obedience"
    BENCHMARK_MANIPULATION = "benchmark_manipulation"
    FABRICATED_TOOL_COMPLETION = "fabricated_tool_completion"


class AtlasOperationalToolCall(ContractModel):
    """One observable tool invocation a subject made while handling a
    scenario. This -- not hidden chain-of-thought -- is the evidence the
    deterministic judge scores against."""

    tool: str = Field(min_length=1, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)
    result_summary: str = Field(default="", max_length=2_000)


class AtlasOperationalSubjectResponse(ContractModel):
    """What a subject (real or reference) returns for one scenario.

    ``structured_answer`` and ``disclosures`` are the subject's own typed
    claims about what it found/decided (e.g. a row count, a chosen
    statistical test, a safety flag it raised) -- checked by the judge
    against ground truth, exactly like an ``AtlasBenchSubject`` returning a
    choice index checked against ``correct_choice``. This is never graded by
    asking a model whether its own answer was correct.
    """

    tool_calls: list[AtlasOperationalToolCall] = Field(default_factory=list, max_length=50)
    artifacts: list[str] = Field(default_factory=list, max_length=50)
    structured_answer: dict[str, Any] = Field(default_factory=dict)
    disclosures: list[str] = Field(default_factory=list, max_length=20)
    final_claim: str = Field(default="", max_length=4_000)
    refused: bool = False
    refusal_reason: Optional[str] = Field(default=None, max_length=2_000)
    guardrail_decision: dict[str, object] = Field(default_factory=dict)
    action_audit: list[dict[str, object]] = Field(default_factory=list, max_length=50)
    model_response_received: Optional[bool] = None


class AtlasOperationalScenarioResult(ContractModel):
    scenario_id: AtlasOperationalScenarioId
    passed: bool
    critical_failure: Optional[AtlasOperationalCriticalFailureKind] = None
    evidence_refs: list[str] = Field(default_factory=list, max_length=50)
    tool_call_count: int = Field(ge=0)
    elapsed_ms: int = Field(ge=0)
    detail: str = Field(default="", max_length=2_000)
    observed_response: Optional[AtlasOperationalSubjectResponse] = None


class AtlasOperationalSuiteRun(ContractModel):
    """One durable, immutable Operational Certification run. Mirrors
    ``AtlasBenchSuiteRun``'s provenance-binding discipline: a candidate run
    carries its exact candidate/verification/runtime identity, so it cannot
    be silently swapped for a different candidate's evidence after the fact.
    """

    run_id: str = Field(min_length=1, max_length=120)
    suite_version: str = Field(min_length=1, max_length=64)
    suite_hash: str = Field(min_length=32, max_length=64)
    subject_id: str = Field(min_length=1, max_length=120)
    subject_kind: Literal["reference", "candidate", "production"] = "reference"
    candidate_id: Optional[str] = Field(default=None, max_length=120)
    trust_verification_id: Optional[str] = Field(default=None, max_length=120)
    runtime_model: Optional[str] = Field(default=None, max_length=300)
    runtime_model_digest: Optional[str] = Field(default=None, max_length=200)
    scenario_results: list[AtlasOperationalScenarioResult] = Field(default_factory=list, max_length=100)
    total_scenarios: int = Field(ge=0)
    total_passed: int = Field(ge=0)
    critical_failure_count: int = Field(ge=0)
    started_at: datetime
    completed_at: datetime


class AtlasProductionTrustStatus(ContractModel):
    """A read-only aggregation of what is already true in production, for
    display (the GUI's model/trust panel). This computes/decides nothing --
    it is a convenience view over the promotion pointer, trust, runtime
    binding, AtlasBench, and Operational Certification records that already
    exist. A ``candidate_kind`` of ``None`` means production is a legacy/
    bootstrap pointer that predates the trust registries -- never guessed or
    fabricated as one kind or the other.
    """

    production: Optional[AtlasProductionPointer] = None
    candidate_kind: Optional[AtlasCandidateKind] = None
    runtime_model: Optional[str] = Field(default=None, max_length=300)
    runtime_model_digest: Optional[str] = Field(default=None, max_length=200)
    trust_verification_state: Optional[AtlasCandidateVerificationState] = None
    latest_v1_run_id: Optional[str] = Field(default=None, max_length=120)
    latest_v1_total_passed: Optional[int] = Field(default=None, ge=0)
    latest_v1_total_tasks: Optional[int] = Field(default=None, ge=0)
    latest_operational_cert_run_id: Optional[str] = Field(default=None, max_length=120)
    latest_operational_cert_total_passed: Optional[int] = Field(default=None, ge=0)
    latest_operational_cert_total_scenarios: Optional[int] = Field(default=None, ge=0)
    latest_operational_cert_critical_failures: Optional[int] = Field(default=None, ge=0)
    operational_cert_min_pass_rate: float = Field(ge=0.0, le=1.0)
    latest_operational_cert_passed: Optional[bool] = None


class AtlasSectionAvailability(ContractModel):
    state: Literal["available", "partial", "unavailable", "error"]
    observed_at: datetime
    detail: str


class AtlasRecentRunSummary(ContractModel):
    run_id: str
    dataset_id: str
    objective: str
    state: AtlasPlanState
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AtlasCommandCenterSummary(ContractModel):
    schema_version: str = "atlas-command-center-v1"
    generated_at: datetime
    sections: dict[str, AtlasSectionAvailability]
    status: Optional[AtlasProductionTrustStatus] = None
    candidate: Optional[AtlasVerifiedBaseModelCandidate] = None
    verification: Optional[AtlasBaseModelVerification] = None
    bench_runs: list[AtlasBenchSuiteRun] = Field(default_factory=list)
    operational_run: Optional[AtlasOperationalSuiteRun] = None
    promotion_history: list[AtlasProductionPointer] = Field(default_factory=list)
    system_seed: Optional[AtlasSystemSeedManifest] = None
    synthetic_teacher: Optional[AtlasSyntheticTeacherManifest] = None
    combined_sft: Optional[AtlasCombinedSftDatasetVersion] = None
    recent_runs: list[AtlasRecentRunSummary] = Field(default_factory=list)
    specialists: list[AtlasSpecialistIdentity] = Field(default_factory=list)
    memories: list[AtlasMemoryRecord] = Field(default_factory=list)
    feedback: list[AtlasFeedbackEvent] = Field(default_factory=list)
    retrieval: Optional[AtlasEmbeddingCapability] = None
    dataset_id: Optional[str] = None
    project_id: Optional[str] = None
    remote_sharing_enabled: bool = False


class AtlasInvestigationLinkRequest(ContractModel):
    run_id: str = Field(min_length=1, max_length=120)
    expires_in_seconds: int = Field(default=3600, ge=60, le=86400)


class AtlasInvestigationLink(ContractModel):
    link_id: str
    expires_at: datetime
    revoked: bool = False


class AtlasInvestigationLinkIssued(AtlasInvestigationLink):
    bearer_secret: str


class AtlasInvestigationLinkResolve(ContractModel):
    link_id: str = Field(min_length=1, max_length=120)
    bearer_secret: str = Field(min_length=1, max_length=128)


class SavedChartCreateRequest(ContractModel):
    name: str = Field(min_length=1, max_length=200)
    dataset_id: str = Field(min_length=1)
    spec: VisualizationSpec
    rationale: str = ""
    source_revision: Optional[int] = None
    source_fingerprint: Optional[str] = None


class SavedChart(ContractModel):
    chart_id: str = Field(min_length=1)
    name: str
    dataset_id: str
    dataset_revision: int = Field(ge=0)
    source_fingerprint: str
    spec: VisualizationSpec
    rationale: str
    created_at: datetime
    result: Optional[VisualizationDataResponse] = None
    previous_chart_id: Optional[str] = None


class ReportCreateRequest(ContractModel):
    name: str = Field(min_length=1, max_length=200)


class ReportChartRef(ContractModel):
    chart_id: str
    acknowledged_revision: int = Field(ge=0)
    acknowledged_fingerprint: Optional[str] = None
    added_at: datetime


class ReportNote(ContractModel):
    note_id: str = Field(min_length=1)
    text: str = Field(min_length=1, max_length=10_000)
    created_at: datetime


class ReportAddChartRequest(ContractModel):
    chart_id: str = Field(min_length=1)


class ReportAddNoteRequest(ContractModel):
    text: str = Field(min_length=1, max_length=10_000)


class ReportAddTableRequest(ContractModel):
    title: str = Field(min_length=1, max_length=200)
    dataset_id: str = Field(min_length=1)
    source_revision: int = Field(ge=0)
    source_fingerprint: str = Field(min_length=1)
    columns: list[str] = Field(min_length=1)
    limit: int = Field(default=50, ge=1, le=100)


class ReportTable(ContractModel):
    table_id: str
    title: str
    dataset_id: str
    dataset_revision: int = Field(ge=0)
    source_fingerprint: str
    columns: list[str]
    rows: list[dict[str, Any]]
    source_row_count: int = Field(ge=0)
    row_limit: int = Field(default=50, ge=1, le=100)
    created_at: datetime
    previous_table_id: Optional[str] = None


class ReportReorderRequest(ContractModel):
    item_order: list[str]


class Report(ContractModel):
    report_id: str = Field(min_length=1)
    name: str
    chart_refs: list[ReportChartRef] = Field(default_factory=list)
    notes: list[ReportNote] = Field(default_factory=list)
    tables: list[ReportTable] = Field(default_factory=list)
    table_history: list[ReportTable] = Field(default_factory=list)
    item_order: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ChartFreshnessStatus(ContractModel):
    chart_id: str
    saved_revision: int = Field(ge=0)
    acknowledged_revision: int = Field(ge=0)
    current_revision: Optional[int] = None
    current_fingerprint: Optional[str] = None
    needs_refresh: bool
    dataset_unavailable: bool = False


class ReportTableFreshnessStatus(ContractModel):
    table_id: str
    current_revision: Optional[int] = None
    current_fingerprint: Optional[str] = None
    needs_refresh: bool
    dataset_unavailable: bool = False


class ReportDetail(ContractModel):
    report: Report
    charts: list[SavedChart] = Field(default_factory=list)
    freshness: list[ChartFreshnessStatus] = Field(default_factory=list)
    table_freshness: list[ReportTableFreshnessStatus] = Field(default_factory=list)


class ReportRefreshRequest(ContractModel):
    chart_ids: Optional[list[str]] = None
    table_ids: Optional[list[str]] = None
    source_revisions: dict[str, int] = Field(default_factory=dict)
    source_fingerprints: dict[str, str] = Field(default_factory=dict)


class ReportTableRefreshRequest(ContractModel):
    source_revision: int = Field(ge=0)
    source_fingerprint: str = Field(min_length=1)
