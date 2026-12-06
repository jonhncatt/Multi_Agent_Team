from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import shlex
import subprocess

from PIL import Image, ImageDraw, ImageFont

from app.config import load_config
from app.local_tools import LocalToolExecutor


_ONE_PIXEL_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9s4nHCwAAAAASUVORK5CYII="
)


def _config(tmp_path: Path):
    config = load_config()
    config.workspace_root = tmp_path
    config.allowed_roots = [tmp_path]
    config.projects_registry_path = tmp_path / "projects.json"
    config.sessions_dir = tmp_path / "sessions"
    config.uploads_dir = tmp_path / "uploads"
    config.token_stats_path = tmp_path / "token_stats.json"
    config.sessions_dir.mkdir(parents=True, exist_ok=True)
    config.uploads_dir.mkdir(parents=True, exist_ok=True)
    return config


def test_public_tool_specs_expose_new_surface_only(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    tool_names = {str(item.get("name") or "") for item in executor.tool_specs}

    assert {
        "exec_command",
        "write_stdin",
        "apply_patch",
        "read_file",
        "list_dir",
        "glob_file_search",
        "search_contents_in_file",
        "search_contents_in_file_multi",
        "read_section",
        "table_extract",
        "fact_check_file",
        "search_codebase",
        "web_search",
        "web_fetch",
        "web_download",
        "sessions_list",
        "sessions_history",
        "image_inspect",
        "image_read",
        "archive_extract",
        "mail_extract_attachments",
        "update_plan",
        "request_user_input",
        "spawn_subagent",
        "wait_subagents",
        "save_skill",
        "list_tasks",
        "save_task",
    }.issubset(tool_names)
    assert {"load_skill", "run_skill_script"}.isdisjoint(tool_names)
    assert {
        "read_text_file",
        "search_text_in_file",
        "multi_query_search",
        "read_section_by_heading",
        "download_web_file",
        "view_image",
        "list_sessions",
        "read_session_history",
        "search_web",
        "fetch_web",
        "read",
        "search_file",
        "search_file_multi",
    }.isdisjoint(tool_names)
    save_task = next(item for item in executor.tool_specs if item.get("name") == "save_task")
    list_tasks = next(item for item in executor.tool_specs if item.get("name") == "list_tasks")
    spawn_subagent = next(item for item in executor.tool_specs if item.get("name") == "spawn_subagent")
    wait_subagents = next(item for item in executor.tool_specs if item.get("name") == "wait_subagents")
    assert list_tasks["parameters"]["properties"]["project_scope"]["default"] == "all_projects"
    assert list_tasks["parameters"]["properties"]["detail_level"]["enum"] == ["summary", "full"]
    assert "approval_token" in save_task["parameters"]["properties"]
    assert "review and approve" in str(save_task.get("description") or "")
    assert "across later Agent runs in the same parent Thread" in str(
        spawn_subagent.get("description") or ""
    )
    assert "current or an earlier Agent run" in str(wait_subagents.get("description") or "")


def test_spawn_subagent_delegates_to_runtime_injected_runner(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    calls = []

    def runner(**kwargs):
        calls.append(dict(kwargs))
        return {"ok": True, "status": "completed", "summary": "isolated result"}

    executor.set_runtime_context(
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        subagent_runner=runner,
    )
    result = executor.execute(
        "spawn_subagent",
        {"task": "Inspect parser files", "role": "explorer", "label": "Parser scan"},
    )

    assert result["ok"] is True
    assert result["summary"] == "isolated result"
    assert calls == [
        {"task": "Inspect parser files", "role": "explorer", "label": "Parser scan"}
    ]


def test_wait_subagents_delegates_to_runtime_injected_waiter(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    calls = []

    def waiter(**kwargs):
        calls.append(dict(kwargs))
        return {"ok": True, "completed": True, "results": [{"subagent_id": "child-1"}]}

    executor.set_runtime_context(
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        subagent_waiter=waiter,
    )
    result = executor.execute(
        "wait_subagents",
        {"subagent_ids": ["child-1"], "timeout_seconds": 12},
    )

    assert result["ok"] is True
    assert result["completed"] is True
    assert calls == [{"subagent_ids": ["child-1"], "timeout_seconds": 12.0}]


def test_list_tasks_resolves_ids_and_can_return_full_cross_project_baseline(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    tasks = [
        {
            "task_id": "task-redmine-123",
            "project_id": "current-project",
            "project_title": "PCBasher",
            "title": "Redmine 123 trim investigation",
            "goal": "Determine whether the driver or firmware is responsible.",
            "summary": "Driver analysis remains active.",
            "progress": ["Collected the failing log"],
            "next_steps": ["Compare the product specification"],
            "decisions": ["Keep the original trace"],
            "blockers": [],
            "artifacts": ["logs/redmine-123.txt"],
            "status": "active",
            "updated_at": "2026-07-29T01:00:00Z",
        },
        {
            "task_id": "task-archived-other",
            "project_id": "other-project",
            "project_title": "Firmware",
            "title": "Old Redmine 123 follow-up",
            "goal": "Preserve the old result.",
            "summary": "Archived baseline.",
            "progress": ["Closed the old ticket"],
            "next_steps": [],
            "decisions": ["Do not reopen without new evidence"],
            "blockers": [],
            "artifacts": ["archive/result.md"],
            "status": "archived",
            "updated_at": "2026-07-20T01:00:00Z",
        },
    ]
    calls: list[dict[str, object]] = []

    def lister(*, project_id=None, include_archived=False, limit=100):
        calls.append(
            {
                "project_id": project_id,
                "include_archived": include_archived,
                "limit": limit,
            }
        )
        return [
            dict(task)
            for task in tasks
            if (not project_id or task["project_id"] == project_id)
            and (include_archived or task["status"] != "archived")
        ][:limit]

    executor.set_runtime_context(
        project_id="current-project",
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        task_lister=lister,
    )

    current = executor.execute("list_tasks", {"query": "Redmine 123"})

    assert current["ok"] is True
    assert current["matched_count"] == 1
    assert current["tasks"][0]["task_id"] == "task-redmine-123"
    assert current["tasks"][0]["summary"] == "Driver analysis remains active."
    assert calls[-1] == {
        "project_id": None,
        "include_archived": False,
        "limit": None,
    }

    archived = executor.execute(
        "list_tasks",
        {
            "query": "task-archived-other",
            "status": "archived",
            "project_scope": "all_projects",
            "detail_level": "full",
            "limit": 1,
        },
    )

    assert archived["ok"] is True
    assert archived["detail_level"] == "full"
    assert archived["matched_count"] == 1
    assert archived["tasks"][0]["task_id"] == "task-archived-other"
    assert archived["tasks"][0]["decisions"] == ["Do not reopen without new evidence"]
    assert archived["tasks"][0]["artifacts"] == ["archive/result.md"]
    assert calls[-1] == {
        "project_id": None,
        "include_archived": True,
        "limit": None,
    }


def test_list_tasks_counts_more_than_five_hundred_candidates_and_marks_compacted_details(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    tasks = [
        {
            "task_id": f"task-{index}",
            "project_id": "project",
            "title": f"Candidate {index}",
            "goal": "g" * 700,
            "summary": "s" * 1300,
            "decisions": ["preserve this"],
            "status": "active",
        }
        for index in range(550)
    ]

    def lister(**_kwargs):
        return tasks

    executor.set_runtime_context(project_id="project", task_lister=lister)
    result = executor.list_tasks(limit=20)

    assert result["ok"] is True
    assert result["matched_count"] == 550
    assert result["returned_count"] == 20
    assert result["results_truncated"] is True
    assert result["details_compacted"] is True
    assert result["tasks"][0]["details_compacted"] is True
    assert result["tasks"][0]["full_detail_available"] is True


def test_save_task_rejects_oversized_payload_instead_of_silently_truncating(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    writes: list[dict[str, object]] = []
    executor.set_runtime_context(
        project_id="project",
        task_writer=lambda **kwargs: writes.append(kwargs) or {"ok": True},
    )

    result = executor.save_task(
        title="t" * 121,
        goal="goal",
        summary="summary",
        progress=["p" * 801],
    )

    assert result["ok"] is False
    assert result["error"]["kind"] == "invalid_task_payload"
    assert {item["field"] for item in result["error"]["violations"]} == {
        "title",
        "progress[0]",
    }
    assert writes == []


def test_save_task_update_requires_exact_single_use_human_approval(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    current_task = {
        "task_id": "task-1",
        "project_id": "source-project",
        "project_title": "Source Project",
        "title": "Investigate firmware",
        "goal": "Identify the failing layer",
        "summary": "Initial investigation.",
        "progress": ["Collected logs"],
        "next_steps": ["Inspect driver"],
        "decisions": [],
        "blockers": [],
        "artifacts": ["failure.log"],
        "status": "active",
        "updated_at": "2026-07-27T01:00:00Z",
    }
    writes: list[dict[str, object]] = []

    def reader(task_id: str):
        return dict(current_task) if task_id == "task-1" else None

    def writer(**kwargs):
        writes.append(dict(kwargs))
        return {"ok": True, "task_id": kwargs["task_id"], "summary": "saved"}

    executor.set_runtime_context(
        session_id="thread-1",
        project_id="selected-project",
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        task_reader=reader,
        task_writer=writer,
    )
    proposed = {
        "task_id": "task-1",
        "title": "Investigate firmware",
        "goal": "Identify the failing layer",
        "summary": "Driver behavior is verified; firmware review remains.",
        "progress": ["Collected logs", "Verified driver behavior"],
        "next_steps": ["Compare the product specification"],
        "decisions": ["Keep the original source project metadata"],
        "blockers": [],
        "artifacts": ["failure.log", "driver-review.md"],
        "status": "active",
    }

    preview = executor.execute("save_task", proposed)

    assert preview["ok"] is False
    assert preview["error_kind"] == "task_update_approval_required"
    assert preview["approval_required"] is True
    assert writes == []
    request = preview["approval_request"]
    assert request["type"] == "task_update"
    assert request["current_task"]["summary"] == "Initial investigation."
    assert request["proposed_task"]["summary"] == proposed["summary"]
    assert request["proposed_task"]["next_steps"] == proposed["next_steps"]
    assert "summary" in request["changed_fields"]
    assert request["default_action"] == "cancel"

    approved = executor.execute(
        "save_task",
        {**proposed, "approval_token": request["approval_token"]},
    )

    assert approved["ok"] is True
    assert approved["task_update_approved"] is True
    assert writes == [proposed]

    reused = executor.execute(
        "save_task",
        {**proposed, "approval_token": request["approval_token"]},
    )
    assert reused["ok"] is False
    assert reused["error_kind"] == "task_update_approval_invalid"
    assert "already used" in reused["summary"]
    assert writes == [proposed]


def test_save_task_unchanged_update_is_idempotent_without_approval_or_write(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    current_task = {
        "task_id": "task-unchanged",
        "project_id": "source-project",
        "project_title": "Source Project",
        "title": "Investigate firmware",
        "goal": "Identify the failing layer",
        "summary": "The durable snapshot is current.",
        "progress": ["Collected logs"],
        "next_steps": ["Inspect driver"],
        "decisions": [],
        "blockers": [],
        "artifacts": ["failure.log"],
        "status": "active",
        "updated_at": "2026-08-08T01:00:00Z",
    }
    writes: list[dict[str, object]] = []
    executor.set_runtime_context(
        session_id="thread-unchanged",
        project_id="selected-project",
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        task_reader=lambda task_id: dict(current_task) if task_id == "task-unchanged" else None,
        task_writer=lambda **kwargs: writes.append(dict(kwargs)) or {"ok": True},
    )

    result = executor.save_task(
        task_id="task-unchanged",
        title=str(current_task["title"]),
        goal=str(current_task["goal"]),
        summary=str(current_task["summary"]),
        progress=list(current_task["progress"]),
        next_steps=list(current_task["next_steps"]),
        decisions=list(current_task["decisions"]),
        blockers=list(current_task["blockers"]),
        artifacts=list(current_task["artifacts"]),
        status=str(current_task["status"]),
    )

    assert result["ok"] is True
    assert result["task_update_unchanged"] is True
    assert result["changed_fields"] == []
    assert "approval_required" not in result
    assert writes == []


def test_save_task_approval_cannot_authorize_changed_content(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    current_task = {
        "task_id": "task-2",
        "project_id": "project-2",
        "project_title": "Project 2",
        "title": "Original",
        "goal": "Original goal",
        "summary": "Original summary",
        "status": "active",
        "updated_at": "2026-07-27T01:00:00Z",
    }
    writes: list[dict[str, object]] = []
    executor.set_runtime_context(
        session_id="thread-2",
        project_id="project-2",
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        task_reader=lambda task_id: dict(current_task) if task_id == "task-2" else None,
        task_writer=lambda **kwargs: writes.append(dict(kwargs)) or {"ok": True},
    )
    proposal = {
        "task_id": "task-2",
        "title": "Reviewed title",
        "goal": "Original goal",
        "summary": "Reviewed summary",
    }
    preview = executor.execute("save_task", proposal)

    tampered = executor.execute(
        "save_task",
        {
            **proposal,
            "title": "Unreviewed title",
            "approval_token": preview["approval_request"]["approval_token"],
        },
    )

    assert tampered["ok"] is False
    assert tampered["error_kind"] == "task_update_approval_invalid"
    assert "reviewed content" in tampered["summary"]
    assert writes == []


def test_exec_command_runs_enabled_skill_python_directly_from_business_project(tmp_path: Path) -> None:
    project_root = tmp_path / "business-project"
    project_root.mkdir()
    skill_root = tmp_path / "vp-install" / "skills" / "team" / "scripted"
    script = skill_root / "scripts" / "check.py"
    script.parent.mkdir(parents=True)
    script.write_text(
        "from pathlib import Path\n"
        "import sys\n"
        "print(Path.cwd().name + ':' + sys.argv[1])\n"
        "print(__file__)\n",
        encoding="utf-8",
    )
    executor = LocalToolExecutor(_config(tmp_path))
    boundary = {
        "permission_profile": "auto",
        "workspace_read_allowed": True,
        "workspace_write_allowed": True,
        "shell_allowed": True,
        "network_allowed": False,
        "allowed_roots": [str(project_root)],
        "writable_roots": [str(project_root)],
        "command_allowed_roots": [str(project_root), str(skill_root)],
        "enabled_skill_roots": [str(skill_root)],
        "cwd": str(project_root),
        "project_root": str(project_root),
    }
    executor.set_runtime_context(
        execution_mode="host",
        project_root=str(project_root),
        cwd=str(project_root),
        runtime_boundary=boundary,
        reserved_skill_roots=[str(skill_root.parent.parent), str(skill_root.parent)],
    )

    result = executor.exec_command(
        cmd=f"python {shlex.quote(str(script))} {shlex.quote('hello world')}",
        cwd=str(project_root),
        yield_time_ms=3000,
    )

    assert result["ok"] is True
    assert result["returncode"] == 0
    assert "business-project:hello world" in result["output"]
    assert str(script) in result["output"]
    assert Path(result["cwd"]) == project_root.resolve()


def test_exec_command_rejects_disabled_skill_script_path(tmp_path: Path) -> None:
    project_root = tmp_path / "business-project"
    project_root.mkdir()
    skill_root = tmp_path / "skills" / "team" / "disabled"
    script = skill_root / "scripts" / "check.py"
    script.parent.mkdir(parents=True)
    script.write_text("print('should not run')\n", encoding="utf-8")
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(
        execution_mode="host",
        project_root=str(project_root),
        cwd=str(project_root),
        runtime_boundary={
            "permission_profile": "auto",
            "workspace_read_allowed": True,
            "workspace_write_allowed": True,
            "shell_allowed": True,
            "network_allowed": False,
            "allowed_roots": [str(project_root)],
            "writable_roots": [str(project_root)],
            "command_allowed_roots": [str(project_root)],
            "enabled_skill_roots": [],
            "cwd": str(project_root),
            "project_root": str(project_root),
        },
        reserved_skill_roots=[str(skill_root.parent.parent)],
    )

    result = executor.exec_command(
        cmd=f"python {shlex.quote(str(script))}",
        cwd=str(project_root),
        yield_time_ms=3000,
    )

    assert result["ok"] is False
    assert result["error_kind"] == "reserved_skill_path"


def test_read_file_allows_enabled_skill_and_rejects_disabled_skill(tmp_path: Path) -> None:
    project_root = tmp_path / "business-project"
    project_root.mkdir()
    enabled_root = tmp_path / "skills" / "team" / "enabled"
    disabled_root = tmp_path / "skills" / "team" / "disabled"
    enabled_file = enabled_root / "SKILL.md"
    disabled_file = disabled_root / "SKILL.md"
    enabled_root.mkdir(parents=True)
    disabled_root.mkdir(parents=True)
    enabled_file.write_text("# Enabled\n", encoding="utf-8")
    disabled_file.write_text("# Disabled\n", encoding="utf-8")
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(
        execution_mode="host",
        project_root=str(project_root),
        cwd=str(project_root),
        runtime_boundary={
            "permission_profile": "auto",
            "workspace_read_allowed": True,
            "workspace_write_allowed": True,
            "shell_allowed": True,
            "network_allowed": False,
            "allowed_roots": [str(project_root), str(enabled_root)],
            "writable_roots": [str(project_root)],
            "command_allowed_roots": [str(project_root), str(enabled_root)],
            "enabled_skill_roots": [str(enabled_root)],
            "cwd": str(project_root),
            "project_root": str(project_root),
        },
        reserved_skill_roots=[str(tmp_path / "skills")],
    )

    enabled_result = executor.read_file(str(enabled_file))
    disabled_result = executor.read_file(str(disabled_file))

    assert enabled_result["ok"] is True
    assert "# Enabled" in enabled_result["content"]
    assert disabled_result["ok"] is False
    assert "out of allowed roots" in str(disabled_result["error"]).lower()


def test_full_access_reads_writes_and_runs_outside_project_without_environment_flag(tmp_path: Path) -> None:
    project_root = tmp_path / "business-project"
    outside_root = tmp_path / "shared-outside-project"
    project_root.mkdir()
    outside_root.mkdir()
    outside_file = outside_root / "note.txt"
    outside_file.write_text("before\n", encoding="utf-8")
    config = _config(tmp_path)
    (outside_root / "show_cwd.py").write_text(
        "from pathlib import Path\nprint(Path.cwd())\n",
        encoding="utf-8",
    )
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(
        execution_mode="host",
        project_root=str(project_root),
        cwd=str(project_root),
        permission_profile="full_access",
        runtime_boundary={
            "permission_profile": "full_access",
            "workspace_read_allowed": True,
            "workspace_write_allowed": True,
            "shell_allowed": True,
            "network_allowed": True,
            "allowed_roots": [str(project_root)],
            "writable_roots": [str(project_root)],
            "command_allowed_roots": [str(project_root)],
            "cwd": str(project_root),
            "project_root": str(project_root),
        },
    )

    read_result = executor.read_file(str(outside_file))
    patch_result = executor.apply_patch(
        patch=(
            "*** Begin Patch\n"
            f"*** Update File: {outside_file}\n"
            "@@\n"
            "-before\n"
            "+after\n"
            "*** End Patch\n"
        )
    )
    command_result = executor.exec_command(
        cmd=f"{config.python_command} show_cwd.py",
        cwd=str(outside_root),
        yield_time_ms=1000,
    )

    assert read_result["ok"] is True
    assert patch_result["ok"] is True
    assert outside_file.read_text(encoding="utf-8") == "after\n"
    assert command_result["ok"] is True
    assert Path(command_result["cwd"]) == outside_root.resolve()


def test_list_dir_is_available_in_a_read_only_runtime_boundary(tmp_path: Path) -> None:
    project_root = tmp_path / "business-project"
    read_root = tmp_path / "shared-read-only"
    project_root.mkdir()
    read_root.mkdir()
    (read_root / "spec.md").write_text("# Spec\n", encoding="utf-8")
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(
        execution_mode="host",
        project_root=str(project_root),
        cwd=str(project_root),
        runtime_boundary={
            "permission_profile": "default",
            "workspace_read_allowed": True,
            "workspace_write_allowed": False,
            "shell_allowed": False,
            "network_allowed": False,
            "allowed_roots": [str(project_root), str(read_root)],
            "writable_roots": [],
            "command_allowed_roots": [],
            "enabled_skill_roots": [],
            "cwd": str(project_root),
            "project_root": str(project_root),
        },
    )

    result = executor.list_dir(str(read_root))

    assert result["ok"] is True
    assert [entry["name"] for entry in result["entries"]] == ["spec.md"]


def test_sessions_list_applies_limit_after_current_project_filter(tmp_path: Path) -> None:
    config = _config(tmp_path)
    (config.sessions_dir / "wanted.json").write_text(
        json.dumps(
            {
                "id": "wanted",
                "project_id": "current-project",
                "turns": [{"role": "user", "text": "Wanted"}],
            }
        ),
        encoding="utf-8",
    )
    os.utime(config.sessions_dir / "wanted.json", (1, 1))
    for index in range(3):
        other_path = config.sessions_dir / f"other-{index}.json"
        other_path.write_text(
            json.dumps(
                {
                    "id": f"other-{index}",
                    "project_id": "other-project",
                    "turns": [{"role": "user", "text": "Other"}],
                }
            ),
            encoding="utf-8",
        )
        os.utime(other_path, (10 + index, 10 + index))
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_id="current-project")

    result = executor.sessions_list(limit=1)

    assert result["ok"] is True
    assert [item["session_id"] for item in result["sessions"]] == ["wanted"]


def test_image_read_uses_registered_handler_and_model_hint(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)
    seen: dict[str, str] = {}

    def _handler(*, path: str, prompt: str, max_output_chars: int, model: str) -> dict[str, object]:
        seen["path"] = path
        seen["prompt"] = prompt
        seen["model"] = model
        seen["max_output_chars"] = str(max_output_chars)
        return {
            "ok": True,
            "visible_text": "HELLO",
            "analysis": "tiny test image",
            "model_capability_status": "ok",
        }

    executor.set_runtime_context(model="gpt-test-image")
    executor.set_image_read_handler(_handler)

    result = executor.image_read(str(image_path), prompt="read it", max_output_chars=1234)

    assert result["ok"] is True
    assert result["visible_text"] == "HELLO"
    assert result["analysis"] == "tiny test image"
    assert result["model_capability_status"] == "ok"
    assert seen["path"] == str(image_path)
    assert seen["prompt"] == "read it"
    assert seen["model"] == "gpt-test-image"
    assert seen["max_output_chars"] == "1234"


def test_image_read_keeps_complete_ocr_text_for_generic_result_paging(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)
    ocr_text = "OCR" * 10000
    monkeypatch.setattr(
        executor,
        "_perform_local_image_ocr",
        lambda *_args, **_kwargs: {
            "ok": True,
            "visible_text": ocr_text,
            "ocr_available": True,
            "engines_tried": ["fake"],
            "ocr_engine": "fake",
        },
    )

    result = executor.image_read(str(image_path), max_output_chars=12000)

    assert result["ok"] is True
    assert result["visible_text"] == ocr_text
    assert result["visible_text_total_chars"] == len(ocr_text)
    assert result["truncated"] is False
    assert result["source_complete"] is True


def test_execute_image_read_accepts_legacy_image_path_argument(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)
    seen: dict[str, str] = {}

    def _handler(*, path: str, prompt: str, max_output_chars: int, model: str) -> dict[str, object]:
        seen["path"] = path
        seen["prompt"] = prompt
        seen["model"] = model
        seen["max_output_chars"] = str(max_output_chars)
        return {
            "ok": True,
            "visible_text": "LEGACY",
            "analysis": "legacy arg alias",
            "model_capability_status": "ok",
        }

    executor.set_runtime_context(model="gpt-test-image")
    executor.set_image_read_handler(_handler)

    result = executor.execute("image_read", {"image_path": str(image_path), "prompt": "legacy", "max_output_chars": 2222})

    assert result["ok"] is True
    assert result["visible_text"] == "LEGACY"
    assert seen["path"] == str(image_path)
    assert seen["prompt"] == "legacy"
    assert seen["model"] == "gpt-test-image"
    assert seen["max_output_chars"] == "2222"


def test_image_read_resolves_upload_id_to_actual_path(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    upload_id = "att-image-1"
    stored_path = config.uploads_dir / f"{upload_id}__tiny.png"
    stored_path.write_bytes(_ONE_PIXEL_PNG)
    (config.uploads_dir / "index.json").write_text(
        json.dumps(
            {
                upload_id: {
                    "id": upload_id,
                    "original_name": "tiny.png",
                    "safe_name": "tiny.png",
                    "path": str(stored_path),
                }
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    seen: dict[str, str] = {}

    def _handler(*, path: str, prompt: str, max_output_chars: int, model: str) -> dict[str, object]:
        seen["path"] = path
        _ = (prompt, max_output_chars, model)
        return {
            "ok": True,
            "visible_text": "UPLOAD",
            "analysis": "resolved from upload id",
            "model_capability_status": "ok",
        }

    executor.set_image_read_handler(_handler)

    result = executor.image_read(upload_id)

    assert result["ok"] is True
    assert seen["path"] == str(stored_path.resolve())
    assert result["path"] == str(stored_path.resolve())


def test_image_read_uses_local_ocr_when_no_runtime_handler(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)

    monkeypatch.setattr(
        LocalToolExecutor,
        "_run_rapidocr_ocr",
        lambda self, path, max_output_chars: {
            "ok": True,
            "engine": "rapidocr",
            "available": True,
            "visible_text": "HELLO OCR"[:max_output_chars],
        },
    )

    result = executor.image_read(str(image_path))

    assert result["ok"] is True
    assert result["visible_text"] == "HELLO OCR"
    assert result["read_strategy"] == "ocr_only"
    assert result["fallback_reason"] == "no_runtime_image_reader"
    assert result["ocr_available"] is True
    assert result["engines_tried"] == ["rapidocr"]
    assert result["model_capability_status"] == "not_invoked"
    assert result["summary"] == "image_read · ocr_only · rapidocr"
    assert result["diagnostics"]["visible_text_preview"] == "HELLO OCR"


def test_image_read_recognizes_text_with_installed_rapidocr(tmp_path: Path) -> None:
    image_path = tmp_path / "ocr.png"
    sample = Image.new("RGB", (640, 160), "white")
    font = ImageFont.load_default(size=64)
    ImageDraw.Draw(sample).text((30, 30), "HELLO OCR", fill="black", font=font)
    sample.save(image_path)

    result = LocalToolExecutor(_config(tmp_path)).image_read(str(image_path))

    assert result["ok"], result
    assert result["engines_tried"] == ["rapidocr"]
    assert result["visible_text"] == "HELLO OCR"


def test_image_read_falls_back_to_tesseract_when_rapidocr_is_unavailable(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)

    monkeypatch.setattr(
        LocalToolExecutor,
        "_run_rapidocr_ocr",
        lambda self, path, max_output_chars: {
            "ok": False,
            "engine": "rapidocr",
            "available": False,
            "error": "rapidocr unavailable",
        },
    )
    monkeypatch.setattr(
        LocalToolExecutor,
        "_run_tesseract_ocr",
        lambda self, path, max_output_chars: {
            "ok": True,
            "engine": "tesseract",
            "available": True,
            "visible_text": "TESSERACT OCR"[:max_output_chars],
        },
    )

    result = executor.image_read(str(image_path))

    assert result["ok"] is True
    assert result["visible_text"] == "TESSERACT OCR"
    assert result["read_strategy"] == "ocr_only"
    assert result["engines_tried"] == ["rapidocr", "tesseract"]
    assert result["ocr_available"] is True


def test_image_read_stays_successful_when_model_visual_path_is_unsupported(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)

    monkeypatch.setattr(
        LocalToolExecutor,
        "_run_rapidocr_ocr",
        lambda self, path, max_output_chars: {
            "ok": True,
            "engine": "rapidocr",
            "available": True,
            "visible_text": "LOCAL OCR"[:max_output_chars],
        },
    )

    def _handler(*, path: str, prompt: str, max_output_chars: int, model: str) -> dict[str, object]:
        _ = (path, prompt, max_output_chars, model)
        return {
            "ok": False,
            "error": "vision unsupported",
            "model_capability_status": "unsupported_by_model",
            "visible_text": "",
            "analysis": "",
        }

    executor.set_image_read_handler(_handler)
    result = executor.image_read(str(image_path))

    assert result["ok"] is True
    assert result["visible_text"] == "LOCAL OCR"
    assert result["read_strategy"] == "ocr_only"
    assert result["model_capability_status"] == "unsupported_by_model"
    assert result["fallback_reason"] == "unsupported_by_model"


def test_image_read_reports_ocr_unavailable_without_runtime_handler(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    image_path = tmp_path / "tiny.png"
    image_path.write_bytes(_ONE_PIXEL_PNG)

    monkeypatch.setattr(
        LocalToolExecutor,
        "_run_rapidocr_ocr",
        lambda self, path, max_output_chars: {
            "ok": False,
            "engine": "rapidocr",
            "available": False,
            "error": "rapidocr unavailable",
        },
    )
    monkeypatch.setattr(
        LocalToolExecutor,
        "_run_tesseract_ocr",
        lambda self, path, max_output_chars: {
            "ok": False,
            "engine": "tesseract",
            "available": False,
            "error": "tesseract missing",
        },
    )

    result = executor.image_read(str(image_path))

    assert result["ok"] is False
    assert result["fallback_reason"] == "ocr_unavailable"
    assert result["ocr_available"] is False
    assert result["summary"] == "image_read · ocr_unavailable"
    assert "rapidocr unavailable" in str(result["error"])
    assert result["diagnostics"]["fallback_reason"] == "ocr_unavailable"


def test_ocr_status_prefers_rapidocr_and_reports_fallbacks(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    monkeypatch.setattr(LocalToolExecutor, "_probe_rapidocr", staticmethod(lambda: ("rapidocr", "")))
    monkeypatch.setattr(LocalToolExecutor, "_probe_tesseract_status", staticmethod(lambda: (False, "tesseract is not installed")))

    status = executor.ocr_status()

    assert status["rapidocr_available"] is True
    assert status["tesseract_available"] is False
    assert status["default_engine"] == "rapidocr"
    assert status["warning"] == ""


def test_read_file_and_search_tools_use_canonical_names(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    code_path = tmp_path / "app.py"
    code_path.write_text("def build_progress():\n    return 'progress checklist'\n", encoding="utf-8")

    read_result = executor.read_file(str(code_path))
    search_result = executor.search_contents_in_file(str(code_path), "progress checklist")
    multi_result = executor.search_contents_in_file_multi(str(code_path), ["build_progress", "checklist"])

    assert read_result["ok"] is True
    assert read_result["tool_name"] == "read_file"
    assert "progress checklist" in str(read_result.get("content") or "")
    assert search_result["ok"] is True
    assert search_result["tool_name"] == "search_contents_in_file"
    assert search_result["match_count"] >= 1
    assert multi_result["ok"] is True
    assert multi_result["tool_name"] == "search_contents_in_file_multi"
    assert multi_result["match_count"] >= 2


def test_list_dir_lists_children_and_glob_file_search_finds_matches(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Demo\n", encoding="utf-8")

    list_result = executor.list_dir(".")
    glob_result = executor.glob_file_search("**/*.py")

    assert list_result["ok"] is True
    assert list_result["tool_name"] == "list_dir"
    assert {item["name"] for item in list_result["entries"]} >= {"src", "README.md"}
    assert {item["type"] for item in list_result["entries"]} >= {"directory", "file"}
    assert glob_result["ok"] is True
    assert glob_result["tool_name"] == "glob_file_search"
    assert "src/main.py" in glob_result["matches"]


def test_glob_file_search_uses_ripgrep_with_anchored_path_glob(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    (tmp_path / "src").mkdir()
    target = tmp_path / "src" / "main.py"
    target.write_text("print('ok')\n", encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(argv, **_kwargs):
        calls.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, b"./src/main.py\0", b"")

    monkeypatch.setattr("app.local_tools.shutil.which", lambda name: "/fake/rg" if name == "rg" else None)
    monkeypatch.setattr("app.local_tools.subprocess.run", fake_run)

    result = executor.glob_file_search("src/*.py", include_ignored=True)

    assert result["ok"] is True
    assert result["search_engine"] == "ripgrep"
    assert result["matches"] == ["src/main.py"]
    assert calls == [[
        "/fake/rg",
        "--files",
        "--threads",
        "0",
        "--hidden",
        "--no-ignore",
        "-0",
        "-g",
        "/src/*.py",
        "--",
        ".",
    ]]


def test_glob_file_search_falls_back_to_pathlib_without_ripgrep(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    (tmp_path / "main.py").write_text("print('ok')\n", encoding="utf-8")
    monkeypatch.setattr("app.local_tools.shutil.which", lambda _name: None)

    result = executor.glob_file_search("*.py")

    assert result["ok"] is True
    assert result["search_engine"] == "python_fallback"
    assert result["matches"] == ["main.py"]


def test_list_dir_rejects_non_directory_and_glob_file_search_handles_no_matches(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    file_path = tmp_path / "notes.txt"
    file_path.write_text("hello\n", encoding="utf-8")

    list_result = executor.list_dir(str(file_path))
    glob_result = executor.glob_file_search("**/*.js")

    assert list_result["ok"] is False
    assert "Not a directory" in str(list_result["error"])
    assert glob_result["ok"] is True
    assert glob_result["tool_name"] == "glob_file_search"
    assert glob_result["count"] == 0
    assert glob_result["matches"] == []


def test_removed_legacy_public_tool_names_return_unknown_tool(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    sample_path = tmp_path / "README.md"
    sample_path.write_text("demo\n", encoding="utf-8")

    for name, arguments in (
        ("read_text_file", {"path": str(sample_path)}),
        ("search_text_in_file", {"path": str(sample_path), "query": "demo"}),
        ("multi_query_search", {"path": str(sample_path), "queries": ["demo"]}),
        ("read_section_by_heading", {"path": str(sample_path), "heading": "demo"}),
        ("download_web_file", {"url": "https://example.com"}),
        ("view_image", {"path": str(sample_path)}),
        ("list_sessions", {"max_sessions": 5}),
        ("read_session_history", {"session_id": "demo"}),
        ("search_web", {"query": "demo"}),
        ("fetch_web", {"url": "https://example.com"}),
        ("read", {"path": str(sample_path)}),
        ("search_file", {"path": str(sample_path), "query": "demo"}),
        ("search_file_multi", {"path": str(sample_path), "queries": ["demo"]}),
    ):
        result = executor.execute(name, arguments)
        assert result["ok"] is False
        assert result["error"]["kind"] == "unknown_tool"
        assert result["error"]["tool"] == name


def test_read_file_rejects_directory_path(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))

    result = executor.read_file(str(tmp_path))

    assert result["ok"] is False
    assert "Use list_dir instead" in str(result["error"])


def test_glob_file_search_returns_project_relative_paths(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    app_dir = tmp_path / "app"
    app_dir.mkdir(exist_ok=True)
    (app_dir / "local_tools.py").write_text("x = 1\n", encoding="utf-8")
    (app_dir / "runtime.py").write_text("y = 2\n", encoding="utf-8")

    result = executor.glob_file_search(pattern="*.py", path="app")

    assert result["ok"] is True
    assert "app/local_tools.py" in result["matches"]
    assert "app/runtime.py" in result["matches"]
    assert not any(str(tmp_path) in item for item in result["matches"])
    assert result["root_ref"] == "project_root"


def test_list_dir_returns_project_relative_entry_paths(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    app_dir = tmp_path / "app"
    app_dir.mkdir(exist_ok=True)
    (app_dir / "local_tools.py").write_text("x = 1\n", encoding="utf-8")

    result = executor.list_dir(path="app")

    assert result["ok"] is True
    assert result["path"] == "app"
    assert result["root_ref"] == "project_root"
    entry_paths = {str(item.get("path") or "") for item in result["entries"]}
    assert "app/local_tools.py" in entry_paths
    assert not any(str(tmp_path) in path for path in entry_paths)


def test_read_file_returns_project_relative_path(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    app_dir = tmp_path / "app"
    app_dir.mkdir(exist_ok=True)
    (app_dir / "local_tools.py").write_text("hello\n", encoding="utf-8")

    result = executor.read_file(path="app/local_tools.py")

    assert result["ok"] is True
    assert result["path"] == "app/local_tools.py"
    assert result["root_ref"] == "project_root"
    assert result["resolved_path"] == str((app_dir / "local_tools.py").resolve())


def test_search_codebase_returns_project_relative_paths(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    app_dir = tmp_path / "app"
    app_dir.mkdir(exist_ok=True)
    target = app_dir / "runtime.py"
    target.write_text("def target_function():\n    return 1\n", encoding="utf-8")

    result = executor.search_codebase(query="target_function", root=".")

    assert result["ok"] is True
    assert result["matches"]
    assert result["matches"][0]["path"] == "app/runtime.py"
    assert str(tmp_path) not in result["matches"][0]["path"]


def test_search_codebase_file_root_returns_structured_not_a_directory_error(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    target = tmp_path / "PLP_10.cpp"
    target.write_text("PLP", encoding="utf-8")

    result = executor.search_codebase(query="PLP", root="PLP_10.cpp")

    assert result["ok"] is False
    assert result["error_kind"] == "not_a_directory"
    assert result["error"] == "Not a directory: PLP_10.cpp"


def test_search_codebase_declares_when_more_than_one_hundred_matches_exist(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    for index in range(125):
        (tmp_path / f"source_{index:03d}.cpp").write_text("needle_token\n", encoding="utf-8")
    (tmp_path / "needle_token_target.cpp").write_text("no content match\n", encoding="utf-8")

    result = executor.search_codebase(query="needle_token", root=".", max_matches=100)

    assert result["ok"] is True
    assert result["returned_count"] == 100
    assert result["truncated"] is True
    assert result["has_more"] is True
    assert result["search_complete"] is False
    assert result["total_matches"] is None
    assert all(item["path"] != "needle_token_target.cpp" for item in result["matches"])
    assert all(item["line"] > 0 for item in result["matches"])


def test_search_contents_scans_plain_text_beyond_old_one_megabyte_boundary(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    target = tmp_path / "large.log"
    target.write_text("x" * 1_050_000 + "\nlate_unique_marker\n", encoding="utf-8")

    result = executor.search_contents_in_file(str(target), "late_unique_marker")

    assert result["ok"] is True
    assert result["match_count"] == 1
    assert result["search_complete"] is True
    assert result["source_complete"] is True


def test_multi_search_loads_plain_text_once_and_reuses_page_index(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    target = tmp_path / "pages.txt"
    target.write_text(
        "--- Page 1 ---\nalpha evidence\n--- Page 2 ---\nbeta evidence\n",
        encoding="utf-8",
    )
    calls = 0
    original = executor._read_searchable_text

    def counted_read(*, path: str, real_path: Path):
        nonlocal calls
        calls += 1
        return original(path=path, real_path=real_path)

    monkeypatch.setattr(executor, "_read_searchable_text", counted_read)

    result = executor.search_contents_in_file_multi(str(target), ["alpha", "beta"])

    assert result["ok"] is True
    assert calls == 1
    assert [item["page_hint"] for item in result["matches"]] == [1, 2]


def test_multi_search_extracts_pdf_pages_once(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    target = tmp_path / "sample.pdf"
    target.write_bytes(b"%PDF-1.4 fake")
    calls = 0

    def fake_pages(_path: Path):
        nonlocal calls
        calls += 1
        return [(1, "alpha evidence"), (2, "beta evidence")]

    monkeypatch.setattr("app.local_tools.extract_pdf_page_texts_from_path", fake_pages)

    result = executor.search_contents_in_file_multi(str(target), ["alpha", "beta"])

    assert result["ok"] is True
    assert calls == 1
    assert [item["page_hint"] for item in result["matches"]] == [1, 2]


def test_fact_check_marks_evidence_list_compaction(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    target = tmp_path / "facts.txt"
    target.write_text("alpha evidence\nbeta evidence\ngamma evidence\n", encoding="utf-8")

    result = executor.fact_check_file(
        str(target),
        "The evidence exists",
        queries=["alpha", "beta", "gamma"],
        max_evidence=2,
    )

    assert result["ok"] is True
    assert result["evidence_count"] == 2
    assert result["observed_evidence_count"] == 3
    assert result["evidence_truncated"] is True
    assert result["search_complete"] is False
    assert result["has_more"] is True


def test_fact_check_stops_after_global_evidence_budget(tmp_path: Path, monkeypatch) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    target = tmp_path / "facts.txt"
    target.write_text("alpha\nbeta\ngamma\ndelta\n", encoding="utf-8")
    calls = 0
    original = executor._search_loaded_document

    def counted_search(document, *, query: str, max_matches: int, context_chars: int):
        nonlocal calls
        calls += 1
        return original(
            document,
            query=query,
            max_matches=max_matches,
            context_chars=context_chars,
        )

    monkeypatch.setattr(executor, "_search_loaded_document", counted_search)

    result = executor.fact_check_file(
        str(target),
        "The evidence exists",
        queries=["alpha", "beta", "gamma", "delta"],
        max_evidence=2,
    )

    assert result["ok"] is True
    assert calls == 3
    assert result["evidence_count"] == 2
    assert result["observed_evidence_count"] == 3
    assert result["evidence_truncated"] is True
    assert result["search_complete"] is False


def test_read_section_can_continue_without_losing_the_remainder(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    content = "A" * 900 + "B" * 900
    target = tmp_path / "spec.md"
    target.write_text(f"1 Target Section\n{content}\n2 Next Section\nstop\n", encoding="utf-8")

    first = executor.read_section(str(target), "Target Section", max_chars=600)
    second = executor.read_section(
        str(target),
        "Target Section",
        max_chars=2000,
        start_char=first["next_start_char"],
    )

    assert first["has_more"] is True
    assert first["next_start_char"] == 600
    combined = str(first["content"]) + str(second["content"])
    assert combined == "1 Target Section\n" + content
    assert second["complete"] is True


def test_list_dir_and_glob_results_can_be_paged(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    for name in ("a.txt", "b.txt", "c.txt"):
        (data_dir / name).write_text(name, encoding="utf-8")

    list_first = executor.list_dir("data", max_entries=2)
    list_second = executor.list_dir("data", max_entries=2, offset=list_first["next_offset"])
    glob_first = executor.glob_file_search("*.txt", path="data", max_results=2)
    glob_second = executor.glob_file_search(
        "*.txt", path="data", max_results=2, offset=glob_first["next_offset"]
    )

    assert [item["name"] for item in list_first["entries"] + list_second["entries"]] == [
        "a.txt", "b.txt", "c.txt"
    ]
    assert glob_first["matches"] + glob_second["matches"] == [
        "data/a.txt", "data/b.txt", "data/c.txt"
    ]
    assert list_first["has_more"] is True
    assert list_second["source_complete"] is True
    assert glob_first["has_more"] is True
    assert glob_second["source_complete"] is True


def test_sessions_list_and_history_return_continuation_offsets(tmp_path: Path) -> None:
    config = _config(tmp_path)
    for index in range(3):
        path = config.sessions_dir / f"session-{index}.json"
        path.write_text(
            json.dumps(
                {
                    "id": f"session-{index}",
                    "project_id": "project",
                    "turns": [
                        {"role": "user", "text": f"turn-{turn}"}
                        for turn in range(5)
                    ],
                }
            ),
            encoding="utf-8",
        )
        os.utime(path, (index + 1, index + 1))
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_id="project")

    first = executor.sessions_list(limit=2)
    second = executor.sessions_list(limit=2, offset=first["next_offset"])
    history_first = executor.sessions_history("session-2", max_turns=2)
    history_second = executor.sessions_history(
        "session-2",
        max_turns=3,
        recent_offset=history_first["next_recent_offset"],
    )

    assert [item["session_id"] for item in first["sessions"] + second["sessions"]] == [
        "session-2", "session-1", "session-0"
    ]
    assert history_first["has_more"] is True
    assert history_first["turns"][0]["text"] == "turn-3"
    assert history_second["turns"][0]["text"] == "turn-0"
    assert history_second["source_complete"] is True


def test_web_search_distinguishes_result_limit_from_response_truncation(tmp_path: Path, monkeypatch) -> None:
    config = _config(tmp_path)
    config.web_allow_all_domains = True
    html = "".join(
        f'<a class="result__a" href="https://example.com/{index}">Result {index}</a>'
        for index in range(8)
    ).encode("utf-8")

    class Response:
        status = 200
        headers = {"Content-Type": "text/html"}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return html

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr("app.local_tools.urllib.request.build_opener", lambda *_args, **_kwargs: Opener())
    executor = LocalToolExecutor(config)

    result = executor.web_search("completeness", max_results=5)

    assert result["ok"] is True
    assert result["returned_count"] == 5
    assert result["observed_count"] == 6
    assert result["results_truncated"] is True
    assert result["response_truncated"] is False
    assert result["search_complete"] is False


def test_web_fetch_reports_pdf_text_extraction_truncation(tmp_path: Path, monkeypatch) -> None:
    config = _config(tmp_path)
    config.web_allow_all_domains = True

    class Response:
        status = 200
        headers = {"Content-Type": "application/pdf", "Content-Disposition": ""}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return b"%PDF-test"

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr("app.local_tools.urllib.request.build_opener", lambda *_args, **_kwargs: Opener())
    monkeypatch.setattr(
        "app.local_tools.extract_pdf_text_from_bytes",
        lambda _raw, max_chars: "P" * max_chars,
    )
    executor = LocalToolExecutor(config)

    result = executor.web_fetch("https://example.com/spec.pdf", max_chars=1000)

    assert result["ok"] is True
    assert result["length"] == 1000
    assert result["content_truncated"] is True
    assert result["response_truncated"] is False
    assert result["truncated"] is True
    assert result["source_complete"] is False
    assert "web_download" in result["continuation"]


def test_broad_glob_in_large_directory_returns_guidance(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    for index in range(600):
        (tmp_path / f"file_{index}.txt").write_text(str(index), encoding="utf-8")

    result = executor.glob_file_search(pattern="**/*", path=".")

    assert result["ok"] is False
    assert result["error"]["kind"] == "broad_glob_on_large_directory"
    assert result["total_matches"] >= 600
    assert "suggested_next_steps" in result
    assert len(json.dumps(result, ensure_ascii=False)) < 20000


def test_broad_glob_in_small_directory_still_works(tmp_path: Path) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    executor.set_runtime_context(project_root=str(tmp_path), cwd=str(tmp_path))
    for index in range(5):
        (tmp_path / f"file_{index}.txt").write_text(str(index), encoding="utf-8")

    result = executor.glob_file_search(pattern="**/*", path=".")

    assert result["ok"] is True
    for index in range(5):
        assert f"file_{index}.txt" in result["matches"]


def test_read_file_returns_email_meta_and_attachment_list(tmp_path: Path, monkeypatch) -> None:
    config = _config(tmp_path)
    executor = LocalToolExecutor(config)
    msg_path = tmp_path / "sample.msg"
    msg_path.write_bytes(b"fake-msg")

    def _fake_extract(path: str, max_chars: int = 0) -> dict[str, object]:
        _ = max_chars
        return {
            "content": "Subject: Demo\n\nBody",
            "email_meta": {
                "subject": "Demo",
                "sender": "alice@example.com",
                "to": "bob@example.com",
                "cc": "",
                "date": "2026-04-19T10:00:00Z",
                "class_type": "IPM.Note",
            },
            "attachment_list": [
                {"name": "chart.png", "size": 123, "mime_hint": "image/png"},
            ],
        }

    monkeypatch.setattr("app.attachments.extract_outlook_msg_payload", _fake_extract)

    result = executor.read_file(str(msg_path))

    assert result["ok"] is True
    assert result["tool_name"] == "read_file"
    assert result["source_format"] == "msg_text_extracted"
    assert result["email_meta"]["subject"] == "Demo"
    assert result["attachment_list"][0]["name"] == "chart.png"
    assert "Body" in str(result.get("content") or "")


def test_apply_patch_supports_check_create_update_and_delete(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    add_patch = "*** Begin Patch\n*** Add File: notes.txt\n+hello\n*** End Patch\n"
    update_patch = "*** Begin Patch\n*** Update File: notes.txt\n@@\n-hello\n+hello world\n*** End Patch\n"
    delete_patch = "*** Begin Patch\n*** Delete File: notes.txt\n*** End Patch\n"

    cwd = str(tmp_path)
    check_result = executor.apply_patch(add_patch, cwd=cwd, check=True)
    assert check_result["ok"] is True
    assert check_result["summary"] == "patch validated"
    assert (tmp_path / "notes.txt").exists() is False

    add_result = executor.apply_patch(add_patch, cwd=cwd)

    assert add_result["ok"] is True
    assert add_result["summary"] == "patch applied"
    assert (tmp_path / "notes.txt").read_text(encoding="utf-8") == "hello\n"
    update_result = executor.apply_patch(update_patch, cwd=cwd)
    assert update_result["ok"] is True
    assert (tmp_path / "notes.txt").read_text(encoding="utf-8") == "hello world\n"
    delete_result = executor.apply_patch(delete_patch, cwd=cwd)
    assert delete_result["ok"] is True
    assert (tmp_path / "notes.txt").exists() is False


def test_apply_patch_returns_structured_failure_for_missing_target(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    delete_patch = "*** Begin Patch\n*** Delete File: missing.txt\n*** End Patch\n"

    result = executor.apply_patch(delete_patch, cwd=str(tmp_path))

    assert result["ok"] is False
    assert "File not found: missing.txt" in str(result["error"])
    assert result["files"] == []


def test_apply_patch_add_existing_file_returns_actionable_structured_failure(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    target = tmp_path / "existing.txt"
    target.write_text("keep me\n", encoding="utf-8")
    add_patch = "*** Begin Patch\n*** Add File: existing.txt\n+replacement\n*** End Patch\n"

    result = executor.apply_patch(add_patch, cwd=str(tmp_path))

    assert result["ok"] is False
    assert result["error"]["kind"] == "file_already_exists"
    assert result["error"]["operation"] == "add"
    assert "*** Update File: existing.txt" in result["error"]["recovery"]
    assert target.read_text(encoding="utf-8") == "keep me\n"


def test_apply_patch_requires_runtime_write_scope_for_team_and_rejects_project_skill_paths(tmp_path: Path) -> None:
    executor = LocalToolExecutor(_config(tmp_path))
    team_root = tmp_path / "vp-install" / "skills" / "team"
    executor.set_runtime_context(
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        runtime_boundary={
            "workspace_write_allowed": True,
            "allowed_roots": [str(tmp_path), str(team_root)],
            "writable_roots": [str(tmp_path), str(team_root)],
            "command_allowed_roots": [str(tmp_path), str(team_root)],
            "team_skill_write_allowed": False,
        },
        reserved_skill_roots=[str(team_root)],
        team_skill_roots=[str(team_root)],
    )

    team_result = executor.apply_patch(
        "*** Begin Patch\n*** Add File: vp-install/skills/team/demo/SKILL.md\n+# Team\n*** End Patch\n",
        cwd=str(tmp_path),
    )
    project_result = executor.apply_patch(
        "*** Begin Patch\n*** Add File: .agents/skills/demo/SKILL.md\n+# Project\n*** End Patch\n",
        cwd=str(tmp_path),
    )

    assert team_result["ok"] is False
    assert team_result["error"]["kind"] == "reserved_skill_path"
    assert "RuntimeBoundary writable scope" in team_result["error"]["message"]
    assert "cannot edit bundled scripts" in team_result["error"]["recovery"]
    assert project_result["ok"] is False
    assert project_result["error"]["kind"] == "reserved_skill_path"
    assert not (tmp_path / ".agents").exists()


def test_apply_patch_updates_existing_team_skill_script_when_runtime_boundary_allows(tmp_path: Path) -> None:
    project_root = tmp_path / "business-project"
    project_root.mkdir()
    team_root = tmp_path / "vp-install" / "skills" / "team"
    skill_root = team_root / "scripted"
    script = skill_root / "scripts" / "collect_env.py"
    script.parent.mkdir(parents=True)
    script.write_text("print('old')\n", encoding="utf-8")
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(
        project_root=str(project_root),
        cwd=str(project_root),
        runtime_boundary={
            "workspace_write_allowed": True,
            "allowed_roots": [str(project_root), str(skill_root)],
            "writable_roots": [str(project_root), str(skill_root)],
            "command_allowed_roots": [str(project_root), str(skill_root)],
            "team_skill_write_allowed": True,
        },
        reserved_skill_roots=[str(team_root)],
        builtin_skill_roots=[str(tmp_path / "vp-install" / "skills" / "builtin")],
        team_skill_roots=[str(team_root)],
    )
    patch = (
        "*** Begin Patch\n"
        f"*** Update File: {script}\n"
        "@@\n"
        "-print('old')\n"
        "+import os\n"
        "+print(os.environ.get('VP_MODE', ''))\n"
        "*** End Patch\n"
    )

    result = executor.apply_patch(patch, cwd=str(project_root))

    assert result["ok"] is True
    assert "os.environ.get" in script.read_text(encoding="utf-8")


def test_apply_patch_never_modifies_builtin_skill_even_if_root_is_writable(tmp_path: Path) -> None:
    builtin_root = tmp_path / "skills" / "builtin"
    skill_file = builtin_root / "protected" / "SKILL.md"
    skill_file.parent.mkdir(parents=True)
    skill_file.write_text("# Protected\n", encoding="utf-8")
    executor = LocalToolExecutor(_config(tmp_path))
    executor.set_runtime_context(
        project_root=str(tmp_path),
        cwd=str(tmp_path),
        runtime_boundary={
            "workspace_write_allowed": True,
            "allowed_roots": [str(tmp_path), str(builtin_root)],
            "writable_roots": [str(tmp_path), str(builtin_root)],
            "command_allowed_roots": [str(tmp_path), str(builtin_root)],
            "team_skill_write_allowed": True,
        },
        reserved_skill_roots=[str(builtin_root)],
        builtin_skill_roots=[str(builtin_root)],
        team_skill_roots=[str(tmp_path / "skills" / "team")],
    )
    patch = (
        "*** Begin Patch\n"
        f"*** Update File: {skill_file}\n"
        "@@\n"
        "-# Protected\n"
        "+# Changed\n"
        "*** End Patch\n"
    )

    result = executor.apply_patch(patch, cwd=str(tmp_path))

    assert result["ok"] is False
    assert result["error"]["kind"] == "reserved_skill_path"
    assert "read-only" in result["error"]["message"]
    assert skill_file.read_text(encoding="utf-8") == "# Protected\n"
