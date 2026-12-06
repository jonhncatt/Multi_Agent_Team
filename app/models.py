from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatSettings(BaseModel):
    provider: str | None = None
    model: str | None = None
    locale: str = "ja-JP"
    max_output_tokens: int = Field(default=16384, ge=120, le=128000)
    max_context_turns: int = Field(
        default=2000,
        ge=2,
        le=2000,
        description="Maximum historical turns considered for the current model context.",
    )
    enable_tools: bool = True
    execution_mode: Literal["host", "docker"] | None = None
    permission_profile: str = "auto"
    reasoning_effort: Literal["none", "low", "medium", "high", "xhigh", "max"] | None = None
    service_tier: Literal["default", "priority"] = "default"
    debug_raw: bool = False
    response_style: Literal["short", "normal", "long"] = "normal"


class ChatRequest(BaseModel):
    session_id: str | None = None
    project_id: str | None = None
    task_id: str | None = Field(default=None, max_length=160)
    message: str = Field(min_length=1)
    client_message_id: str | None = Field(default=None, max_length=160)
    client_submitted_at_ms: int | None = None
    attachment_ids: list[str] = Field(default_factory=list)
    clear_attachment_context: bool = False
    user_input_response: dict[str, Any] = Field(default_factory=dict)
    settings: ChatSettings = Field(default_factory=ChatSettings)


class ChatSteerRequest(BaseModel):
    message: str = Field(min_length=1)
    client_steer_id: str | None = None


class EvalRunRequest(BaseModel):
    cases: str = "evals/agent_workflow_cases.json"
    name: str = ""
    repeat: int = Field(default=3, ge=1, le=10)
    provider: str = ""
    model: str = ""
    output: str = ""
    live: bool = False
    keep_workspaces: bool = False


class ProviderModelsRefreshResponse(BaseModel):
    ok: bool = True
    provider: str
    models: list[str] = Field(default_factory=list)
    model_options: list[str] = Field(default_factory=list)
    updated_at: str = ""
    provider_options: list[dict[str, object]] = Field(default_factory=list)


class ToolEvent(BaseModel):
    name: str
    input: dict | None = None
    raw_tool_call: dict[str, Any] = Field(default_factory=dict)
    raw_arguments: Any = None
    normalized_arguments: dict[str, Any] = Field(default_factory=dict)
    validation_result: dict[str, Any] = Field(default_factory=dict)
    arguments_preview: str = ""
    preview_error: str = ""
    schema_validation: dict[str, Any] = Field(default_factory=dict)
    output_preview: str
    result_preview: Any = None
    status: str = "ok"
    group: str = ""
    source: str = ""
    summary: str = ""
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    source_refs: list[str] = Field(default_factory=list)
    project_root: str = ""
    cwd: str = ""


class ExecutionTraceEntry(BaseModel):
    step_index: int = 0
    action_type: str = "direct_answer"
    status: str = "completed"
    title: str = ""
    tool_name: str = ""
    tool_names: list[str] = Field(default_factory=list)
    result_summary: str = ""
    observation_summary: str = ""
    error: str = ""
    detail: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


class ProgressSignal(BaseModel):
    has_progress: bool = False
    score: int = 0
    kind: str = ""
    summary: str = ""
    action_fingerprint: str = ""
    tool_name: str = ""
    detail: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


class TraceEventPayload(BaseModel):
    id: str = ""
    run_id: str = ""
    type: str = ""
    title: str = ""
    detail: str = ""
    status: str = "running"
    timestamp: float = 0.0
    duration_ms: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    parent_id: str | None = None
    visible: bool = True


class TurnChanges(BaseModel):
    files: list[dict[str, Any]] = Field(default_factory=list)
    count: int = 0
    retained: bool = False
    possible_untracked_changes: bool = False
    verification: dict[str, Any] = Field(default_factory=dict)


class MessageActivity(BaseModel):
    run_id: str = ""
    trace_ref: str = ""
    tool_count: int = 0
    status: str = "idle"
    summary: str = ""
    activity_loaded: bool = False
    debug_loaded: bool = False
    full_loaded: bool = False
    started_at: float = 0.0
    turn_started_at: float = 0.0
    finished_at: float = 0.0
    run_duration_ms: int = 0
    final_elapsed_ms: int = 0
    activity_summary: str = ""
    triggering_user_message: str = ""
    triggering_user_turn_id: str = ""
    session_id: str = ""
    thread_id: str = ""
    model_draft: str = ""
    final_answer: str = ""
    runtime_error: dict[str, Any] = Field(default_factory=dict)
    runtime_outcome: dict[str, Any] = Field(default_factory=dict)
    runtime_inspector: dict[str, Any] = Field(default_factory=dict)
    task_completion: dict[str, Any] = Field(default_factory=dict)
    turn_changes: TurnChanges = Field(default_factory=TurnChanges)
    tool_boundary_clean: bool | None = None
    plan: list[dict[str, Any]] = Field(default_factory=list)
    plan_explanation: str = ""
    tool_items: list[dict[str, Any]] = Field(default_factory=list)
    live_items: list[dict[str, Any]] = Field(default_factory=list)
    llm_exchanges: list[dict[str, Any]] = Field(default_factory=list)
    thread_items: list[dict[str, Any]] = Field(default_factory=list)
    turn_trace: dict[str, Any] = Field(default_factory=dict)
    trace_events: list[TraceEventPayload] = Field(default_factory=list)


class DebugFlowItem(BaseModel):
    step: int
    stage: str
    title: str
    detail: str


class HookTelemetryItem(BaseModel):
    phase: str
    handler: str
    changed_fields: list[str] = Field(default_factory=list)
    route_changed: bool = False
    task_type_before: str = ""
    task_type_after: str = ""
    primary_intent_before: str = ""
    primary_intent_after: str = ""
    execution_policy_before: str = ""
    execution_policy_after: str = ""
    prompt_injection_count: int = 0
    trace_note_count: int = 0
    debug_entry_count: int = 0


class AgentPanel(BaseModel):
    role: str
    title: str
    kind: Literal["agent", "processor", "hybrid"] = "agent"
    summary: str = ""
    bullets: list[str] = Field(default_factory=list)


class RoleRuntimeState(BaseModel):
    role: str
    status: Literal["idle", "seen", "active", "current", "done", "skipped", "failed"] = "idle"
    phase: str = ""
    detail: str = ""


class AnswerCitation(BaseModel):
    id: str
    source_type: Literal["web", "document", "codebase", "table", "tool", "other"] = "other"
    kind: Literal["evidence", "candidate"] = "evidence"
    tool: str = ""
    label: str = ""
    path: str | None = None
    url: str | None = None
    title: str | None = None
    domain: str | None = None
    locator: str | None = None
    excerpt: str = ""
    published_at: str | None = None
    warning: str | None = None
    confidence: Literal["high", "medium", "low"] = "medium"


class AnswerClaim(BaseModel):
    statement: str
    citation_ids: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"
    status: Literal["supported", "partially_supported", "needs_review"] = "supported"


class AnswerBundle(BaseModel):
    summary: str = ""
    claims: list[AnswerClaim] = Field(default_factory=list)
    citations: list[AnswerCitation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    llm_calls: int = 0
    estimated_cost_usd: float = 0.0
    pricing_known: bool = False
    pricing_model: str | None = None
    input_price_per_1m: float | None = None
    output_price_per_1m: float | None = None


class TokenTotals(BaseModel):
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0


class ContextMeter(BaseModel):
    estimated_tokens: int = 0
    estimated_payload_tokens: int = 0
    overhead_tokens: int = 0
    context_window: int = 0
    model_max_context_window: int = 0
    effective_context_window: int = 0
    auto_compact_token_limit: int = 0
    danger_compact_token_limit: int = 0
    history_soft_limit_tokens: int = 0
    history_noise_tokens: int = 0
    remaining_tokens: int = 0
    used_ratio: float = 0.0
    remaining_ratio: float = 0.0
    used_percent: int = 0
    remaining_percent: int = 100
    threshold_source: str = ""
    estimate_source: str = ""
    observed_input_tokens: int = 0
    context_window_known: bool = False
    compaction_enabled: bool = False
    last_compacted_at: str = ""
    estimate_mode: str = ""
    stale: bool = False
    calculation_ms: int = 0
    updated_at: str = ""
    exact_updated_at: str = ""
    compact_recommendation: str = "none"
    compact_reason: str = ""
    warning: str = ""


class CompactionStatus(BaseModel):
    enabled: bool = False
    mode: str = ""
    replacement_history_mode: bool = False
    generation: int = 0
    compacted_history_present: bool = False
    compacted_history_chars: int = 0
    compacted_until_item_id: str = ""
    compacted_until_turn_id: str = ""
    retained_turn_ids: list[str] = Field(default_factory=list)
    retained_turn_count: int = 0
    estimated_context_tokens: int = 0
    estimated_payload_tokens: int = 0
    model: str = ""
    current_tokens: int = 0
    projected_tokens: int = 0
    remaining_tokens: int = 0
    model_max_context_window: int = 0
    operational_context_window: int = 0
    effective_context_window: int = 0
    auto_compact_token_limit: int = 0
    danger_compact_token_limit: int = 0
    history_soft_limit_tokens: int = 0
    history_noise_tokens: int = 0
    incomplete_protocol_transactions: int = 0
    threshold_source: str = ""
    auto_compact_limit_source: str = ""
    estimate_source: str = ""
    observed_input_tokens: int = 0
    observed_projected_tokens: int = 0
    estimated_static_tokens: int = 0
    context_window_known: bool = False
    previous_model: str = ""
    previous_operational_context_window: int = 0
    model_changed: bool = False
    model_downgraded: bool = False
    context_window_status: dict[str, Any] = Field(default_factory=dict)
    last_compacted_at: str = ""
    last_compaction_reason: str = ""
    last_compaction_phase: str = ""
    estimate_mode: str = ""
    context_estimate_updated_at: str = ""
    context_exact_updated_at: str = ""
    calculation_ms: int = 0
    compact_recommendation: str = "none"
    compact_reason: str = ""
    warning: str = ""


class CompactRequest(BaseModel):
    trigger: Literal["manual", "auto"] = "manual"


class CompactResponse(BaseModel):
    ok: bool = True
    session_id: str = ""
    thread_id: str = ""
    compacted: bool = False
    summary: str = ""
    context_meter: ContextMeter = Field(default_factory=ContextMeter)
    compaction_status: CompactionStatus = Field(default_factory=CompactionStatus)


class ChatResponse(BaseModel):
    session_id: str
    thread_id: str | None = None
    turn_id: str = ""
    run_id: str | None = None
    agent_id: str = "vintage_programmer"
    agent_title: str = "Vintage Programmer"
    selected_business_module: str = ""
    effective_model: str | None = None
    queue_wait_ms: int = 0
    text: str
    final_answer: str = ""
    model_draft: str = ""
    runtime_error: dict[str, Any] = Field(default_factory=dict)
    tool_boundary_clean: bool | None = None
    tool_events: list[ToolEvent] = Field(default_factory=list)
    attachment_context_mode: Literal["none", "explicit", "auto_linked", "cleared"] = "none"
    effective_attachment_ids: list[str] = Field(default_factory=list)
    auto_linked_attachment_ids: list[str] = Field(default_factory=list)
    auto_linked_attachment_names: list[str] = Field(default_factory=list)
    missing_attachment_ids: list[str] = Field(default_factory=list)
    attachment_context_key: str = ""
    permission_profile: str = "auto"
    turn_status: str = "completed"
    task_completion: dict[str, Any] = Field(default_factory=dict)
    turn_changes: TurnChanges = Field(default_factory=TurnChanges)
    plan: list[dict[str, Any]] = Field(default_factory=list)
    pending_user_input: dict[str, Any] = Field(default_factory=dict)
    pending_approval: dict[str, Any] = Field(default_factory=dict)
    current_task_focus: dict[str, Any] = Field(default_factory=dict)
    work_cursor: dict[str, Any] = Field(default_factory=dict)
    task_state: dict[str, Any] = Field(default_factory=dict)
    task_state_delta: dict[str, Any] | None = None
    task_state_validation: dict[str, Any] | None = None
    recent_tasks: list[dict[str, Any]] = Field(default_factory=list)
    activity: MessageActivity = Field(default_factory=MessageActivity)
    context_meter: ContextMeter = Field(default_factory=ContextMeter)
    compaction_status: CompactionStatus = Field(default_factory=CompactionStatus)
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
    session_token_totals: TokenTotals = Field(default_factory=TokenTotals)
    global_token_totals: TokenTotals = Field(default_factory=TokenTotals)
    inspector: dict[str, object] = Field(default_factory=dict)
    turn_count: int
    summarized: bool = False


class UploadResponse(BaseModel):
    id: str
    name: str
    mime: str
    size: int
    kind: Literal["image", "document", "other"]
    upload_status: str = "stored"
    bytes_written: int = 0
    duration_ms: int = 0
    metadata_index_mode: str = ""


class NewSessionResponse(BaseModel):
    session_id: str
    project_id: str = ""


class NewSessionRequest(BaseModel):
    project_id: str | None = None


class UpdateSessionTitleRequest(BaseModel):
    title: str = Field(default="", max_length=120)


class UpdateSessionTitleResponse(BaseModel):
    ok: bool
    session_id: str
    title: str = ""
    display_title: str = ""
    has_custom_title: bool = False


class DeleteSessionResponse(BaseModel):
    ok: bool
    session_id: str


class SessionTurn(BaseModel):
    id: str = ""
    role: str
    text: str
    answer_bundle: AnswerBundle = Field(default_factory=AnswerBundle)
    activity: MessageActivity = Field(default_factory=MessageActivity)
    run_artifact: dict[str, Any] = Field(default_factory=dict)
    created_at: str | None = None


class SessionDetailResponse(BaseModel):
    session_id: str
    title: str | None = None
    display_title: str | None = None
    has_custom_title: bool | None = None
    pinned: bool = False
    summary: str = ""
    turn_count: int = 0
    project_id: str = ""
    project_title: str = ""
    project_root: str = ""
    git_branch: str = ""
    cwd: str = ""
    agent_state: dict[str, object] = Field(default_factory=dict)
    work_cursor: dict[str, Any] = Field(default_factory=dict)
    task_state: dict[str, Any] = Field(default_factory=dict)
    recent_tasks: list[dict[str, Any]] = Field(default_factory=list)
    artifact_memory_preview: list[dict[str, Any]] = Field(default_factory=list)
    context_meter: ContextMeter = Field(default_factory=ContextMeter)
    compaction_status: CompactionStatus = Field(default_factory=CompactionStatus)
    pending_interaction: dict[str, Any] = Field(default_factory=dict)
    thread_items: list[dict[str, Any]] = Field(default_factory=list)
    turns: list[SessionTurn] = Field(default_factory=list)


class SessionListItem(BaseModel):
    session_id: str
    title: str = ""
    has_custom_title: bool = False
    pinned: bool = False
    preview: str = ""
    turn_count: int = 0
    project_id: str = ""
    project_title: str = ""
    project_root: str = ""
    git_branch: str = ""
    cwd: str = ""
    updated_at: str = ""
    created_at: str = ""
    activity_at: str = ""
    activity_revision: int = 0
    activity_kind: str = ""


class SessionListResponse(BaseModel):
    sessions: list[SessionListItem] = Field(default_factory=list)


class ThreadDetailResponse(BaseModel):
    thread_id: str
    session_id: str = ""
    title: str | None = None
    display_title: str | None = None
    has_custom_title: bool | None = None
    pinned: bool = False
    summary: str = ""
    turn_count: int = 0
    project_id: str = ""
    project_title: str = ""
    project_root: str = ""
    git_branch: str = ""
    cwd: str = ""
    status: Literal["not_loaded", "idle", "active", "system_error"] = "idle"
    activity_at: str = ""
    activity_revision: int = 0
    activity_kind: str = ""
    agent_state: dict[str, object] = Field(default_factory=dict)
    work_cursor: dict[str, Any] = Field(default_factory=dict)
    task_state: dict[str, Any] = Field(default_factory=dict)
    recent_tasks: list[dict[str, Any]] = Field(default_factory=list)
    artifact_memory_preview: list[dict[str, Any]] = Field(default_factory=list)
    context_meter: ContextMeter = Field(default_factory=ContextMeter)
    compaction_status: CompactionStatus = Field(default_factory=CompactionStatus)
    pending_interaction: dict[str, Any] = Field(default_factory=dict)
    thread_items: list[dict[str, Any]] = Field(default_factory=list)
    turns: list[SessionTurn] = Field(default_factory=list)


class ThreadListItem(BaseModel):
    thread_id: str
    session_id: str = ""
    title: str = ""
    has_custom_title: bool = False
    pinned: bool = False
    preview: str = ""
    turn_count: int = 0
    project_id: str = ""
    project_title: str = ""
    project_root: str = ""
    git_branch: str = ""
    cwd: str = ""
    updated_at: str = ""
    created_at: str = ""
    activity_at: str = ""
    activity_revision: int = 0
    activity_kind: str = ""
    status: Literal["not_loaded", "idle", "active", "system_error"] = "idle"


class ThreadListResponse(BaseModel):
    threads: list[ThreadListItem] = Field(default_factory=list)


class ProjectDescriptor(BaseModel):
    project_id: str
    title: str
    root_path: str
    created_at: str = ""
    updated_at: str = ""
    last_opened_at: str = ""
    pinned: bool = False
    is_default: bool = False
    git_root: str = ""
    git_branch: str = ""
    is_worktree: bool = False
    profile_key: str = ""
    profile_display_name: str = ""
    profile_available: bool = False


class ProjectListResponse(BaseModel):
    projects: list[ProjectDescriptor] = Field(default_factory=list)


class ProjectProfileDescriptor(BaseModel):
    profile_key: str
    profile_id: str
    scope: Literal["builtin", "team"]
    display_name: str
    description: str = ""


class ProjectProfileListResponse(BaseModel):
    profiles: list[ProjectProfileDescriptor] = Field(default_factory=list)


class ProjectProfileBindingRequest(BaseModel):
    profile_key: str = Field(default="", max_length=160)


class ProjectCreateRequest(BaseModel):
    root_path: str = Field(min_length=1)
    title: str = Field(default="", max_length=120)


class ProjectUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    pinned: bool | None = None


class ProjectDeleteResponse(BaseModel):
    ok: bool
    project_id: str
    deleted_session_count: int = 0


class NewThreadResponse(BaseModel):
    thread_id: str
    session_id: str = ""
    project_id: str = ""


class ThreadUpdateRequest(BaseModel):
    pinned: bool


class DeleteThreadResponse(BaseModel):
    ok: bool
    thread_id: str
    session_id: str = ""


class SkillDeleteResponse(BaseModel):
    ok: bool
    skill_id: str


class ToolDescriptor(BaseModel):
    name: str
    group: str
    source: str
    enabled: bool = True
    read_only: bool = False
    requires_evidence: bool = False
    summary: str = ""


class SkillDescriptor(BaseModel):
    key: str = ""
    scope: str = "team"
    source: str = "team"
    name: str = ""
    description: str = ""
    path: str
    enabled: bool = False
    read_only: bool = False
    validation_status: str = "valid"
    content: str = ""
    id: str = ""
    title: str = ""
    summary: str = ""


class SpecDescriptor(BaseModel):
    name: str
    path: str
    resolved_path: str = ""
    locale: str = "zh-CN"
    fallback_from_base: bool = False
    editable: bool = True
    validation_status: str = "valid"
    content: str = ""


class WorkbenchToolsResponse(BaseModel):
    tools: list[ToolDescriptor] = Field(default_factory=list)


class WorkbenchSkillsResponse(BaseModel):
    skills: list[SkillDescriptor] = Field(default_factory=list)
    migration: dict[str, Any] = Field(default_factory=dict)


class WorkbenchSpecsResponse(BaseModel):
    specs: list[SpecDescriptor] = Field(default_factory=list)


class TaskDescriptor(BaseModel):
    schema_version: int = 1
    task_id: str
    project_id: str
    project_title: str = ""
    project_root: str = ""
    title: str
    status: Literal["active", "blocked", "completed", "archived"] = "active"
    goal: str
    summary: str
    progress: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    source_thread_id: str = ""
    last_loaded_thread_id: str = ""
    last_loaded_at: str = ""
    created_at: str = ""
    updated_at: str = ""


class TaskListResponse(BaseModel):
    tasks: list[TaskDescriptor] = Field(default_factory=list)


class TaskUpsertRequest(BaseModel):
    project_id: str = Field(min_length=1, max_length=160)
    title: str = Field(min_length=1, max_length=120)
    goal: str = Field(min_length=1, max_length=4000)
    summary: str = Field(min_length=1, max_length=12000)
    status: Literal["active", "blocked", "completed", "archived"] = "active"
    progress: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    decisions: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)


class TaskDeleteResponse(BaseModel):
    ok: bool
    task_id: str


class SkillUpsertRequest(BaseModel):
    content: str = Field(min_length=1)


class ToggleSkillRequest(BaseModel):
    enabled: bool | None = None


class SpecUpsertRequest(BaseModel):
    content: str = Field(min_length=1)


class HealthResponse(BaseModel):
    ok: bool
    app_version: str = ""
    build_version: str = ""
    uptime_sec: int = 0
    process_id: int = 0


class BootstrapResponse(BaseModel):
    ok: bool
    app_title: str = ""
    app_version: str = ""
    build_version: str = ""
    default_locale: str = "ja-JP"
    supported_locales: list[str] = Field(default_factory=list)
    default_model: str = ""
    model_options: list[str] = Field(default_factory=list)
    allow_custom_model: bool = True
    llm_provider: str = ""
    provider_options: list[dict[str, object]] = Field(default_factory=list)
    auth_mode: str = ""
    execution_mode_default: Literal["host", "docker"] = "host"
    docker_available: bool = False
    docker_message: str | None = None
    platform_name: str = ""
    workspace_root: str = ""
    allowed_roots: list[str] = Field(default_factory=list)
    default_permission_profile: str = "auto"
    default_max_output_tokens: int = 16384
    max_upload_mb: int = 0
    web_allow_all_domains: bool = True
    web_allowed_domains: list[str] = Field(default_factory=list)
    default_project_id: str = ""
    agent: dict[str, object] = Field(default_factory=dict)


class RuntimeStatusResponse(BaseModel):
    ok: bool
    project_id: str = ""
    project_title: str = ""
    project_root: str = ""
    git_branch: str = ""
    cwd: str = ""
    runtime_status: dict[str, object] = Field(default_factory=dict)
    # Legacy response key kept for clients written before model-only image reading.
    ocr_status: dict[str, object] = Field(default_factory=dict)
    context_meter: ContextMeter = Field(default_factory=ContextMeter)
    compaction_status: CompactionStatus = Field(default_factory=CompactionStatus)


class AppUpdateCommandResult(BaseModel):
    command: str = ""
    exit_code: int = 0
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


class AppUpdateResponse(BaseModel):
    ok: bool
    repo_root: str = ""
    branch: str = ""
    remote: str = ""
    remote_branch: str = ""
    upstream: str = ""
    before: str = ""
    after: str = ""
    dirty_before_update: bool = False
    commands: list[AppUpdateCommandResult] = Field(default_factory=list)
    failed_command: str = ""
    exit_code: int = 0
    stdout: str = ""
    stderr: str = ""
    message: str = ""


class AppStatusResponse(BaseModel):
    ok: bool
    version: str = ""
    commit: str = ""
    local_commit: str = ""
    remote_commit: str = ""
    branch: str = ""
    remote: str = ""
    remote_branch: str = ""
    remote_url: str = ""
    upstream: str = ""
    upstream_ref: str = ""
    repo_root: str = ""
    is_git_repo: bool = False
    update_available: bool = False
    behind_count: int = 0
    ahead_count: int = 0
    checked_at: str = ""
    message: str = ""
    diagnostic: dict[str, Any] = Field(default_factory=dict)


class FolderPickerRequest(BaseModel):
    initial_path: str = ""


class FolderPickerResponse(BaseModel):
    ok: bool
    path: str = ""
    cancelled: bool = False
    supported: bool = True
    message: str = ""


class KernelManifestUpdateRequest(BaseModel):
    router: str | None = None
    policy: str | None = None
    attachment_context: str | None = None
    finalizer: str | None = None
    tool_registry: str | None = None
    providers: dict[str, str] = Field(default_factory=dict)


class TokenStatsResponse(BaseModel):
    totals: TokenTotals = Field(default_factory=TokenTotals)
    sessions: dict[str, TokenTotals] = Field(default_factory=dict)
    records: list[dict] = Field(default_factory=list)


class ClearStatsResponse(BaseModel):
    ok: bool


class SandboxDrillRequest(BaseModel):
    execution_mode: Literal["host", "docker"] | None = None


class SandboxDrillStep(BaseModel):
    name: str
    ok: bool
    detail: str
    duration_ms: int = 0


class SandboxDrillResponse(BaseModel):
    ok: bool
    run_id: str
    execution_mode: Literal["host", "docker"] = "host"
    docker_available: bool = False
    docker_message: str | None = None
    summary: str = ""
    steps: list[SandboxDrillStep] = Field(default_factory=list)
