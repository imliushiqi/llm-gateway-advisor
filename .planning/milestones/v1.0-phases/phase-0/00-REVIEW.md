---
phase: phase-0
reviewed: 2026-05-29T00:00:00Z
depth: standard
files_reviewed: 12
files_reviewed_list:
  - .planning/phases/phase-0/docs/anthropic-contract-gap-ledger.md
  - .planning/phases/phase-0/docs/api-contract-draft.md
  - .planning/phases/phase-0/docs/canonical-transcript-model-draft.md
  - .planning/phases/phase-0/docs/config-shape-draft.md
  - .planning/phases/phase-0/docs/provider-adapter-interface-draft.md
  - .planning/phases/phase-0/docs/streaming-orchestration-risk-register.md
  - .planning/phases/phase-0/fixtures/manifest.yaml
  - .planning/phases/phase-0/fixtures/non-stream-basic.yaml
  - .planning/phases/phase-0/fixtures/stream-hold-resume.yaml
  - .planning/phases/phase-0/NYQUIST-VALIDATION.md
  - .planning/phases/phase-0/scripts/verify_phase0_fixtures.py
  - .planning/phases/phase-0/SUMMARY.md
findings:
  critical: 0
  warning: 3
  info: 0
  total: 3
status: issues_found
---

# Phase 0: Code Review Report

**Reviewed:** 2026-05-29T00:00:00Z
**Depth:** standard
**Files Reviewed:** 12
**Status:** issues_found

## Summary

本次评审主要覆盖 Phase 0 规划文档、fixture 草案和唯一的可执行校验脚本。大部分问题集中在“文档承诺的覆盖面”和“脚本实际校验能力”不一致：规划文档把若干 fixture 家族描述为既定合同，但 manifest 与校验器并未要求它们存在；同时，校验脚本以缩进字符串解析 YAML，导致格式上等价的 YAML 变更会被误判为错误。文档本身主要是规划性风险，真正可执行风险集中在 `verify_phase0_fixtures.py`。

## Warnings

### WR-01: 校验脚本用缩进字符串解析 YAML，等价 YAML 改写会被误判

**Classification:** WARNING
**File:** `.planning/phases/phase-0/scripts/verify_phase0_fixtures.py:27-65`
**Issue:** `manifest_blocks()`、`scalar()` 和 `list_values()` 都依赖固定缩进和字段顺序，例如只识别 `"  - fixture_id:"`、`"    key:"`、`"      - value"`。这意味着只要有人把同一份合法 YAML 做了无语义的格式调整（如改变缩进风格、重排字段、加入注释后重新格式化），脚本就可能报出 `manifest has no fixture entries`、`missing covered_requirements` 等假阳性结果。作为唯一自动验证器，这会让 Phase 0 的验收对文本排版而不是对结构内容敏感。
**Fix:** 改为使用真实 YAML 解析器读取结构化数据，再在解析后的对象上验证字段。例如：

```python
import yaml

manifest_data = yaml.safe_load(read(MANIFEST))
fixtures = manifest_data.get("fixtures", [])
for entry in fixtures:
    fixture_id = entry["fixture_id"]
    requirements = entry.get("covered_requirements", [])
```

### WR-02: API 草案声明了 5 个 golden fixture family，但 manifest/校验器只覆盖其中 2 个

**Classification:** WARNING
**File:** `.planning/phases/phase-0/docs/api-contract-draft.md:123-129`
**Issue:** API 草案把 `stream_text_minimal`、`provider_error_normalized`、`unknown_stop_reason_preserved` 与另外两个 fixture 一起列为 Golden Fixture Families，但实际 `manifest.yaml` 只有 `non_stream_text_minimal` 和 `stream_tool_use_with_advisor_hold` 两项，校验器也仅在 `.planning/phases/phase-0/scripts/verify_phase0_fixtures.py:116-119` 强制这两个 ID 存在。结果是文档对下游传达了“这些 fixture family 已纳入合同基线”的信号，但自动验证并不会发现另外 3 个 family 缺失，R22 覆盖面被高估。
**Fix:** 二选一并保持一致：

- 如果这 3 个 family 现在就是 Phase 0 必需项，就把它们补进 `manifest.yaml`、新增对应 fixture 文件，并更新 `required_ids`。
- 如果它们只是未来候选项，就把 API 草案改写为“planned fixture families”或显式标注“not yet implemented in Phase 0 baseline”。

### WR-03: manifest 中的文档引用未做存在性校验，链接漂移不会被自动发现

**Classification:** WARNING
**File:** `.planning/phases/phase-0/fixtures/manifest.yaml:9-10,24-25`
**Issue:** 每个 fixture 都声明了 `contract_reference` 和 `transcript_reference`，但 `verify_phase0_fixtures.py:94-115` 只校验 fixture 文件、requirement token 和少量事件 token，从未检查这些引用目标是否存在、anchor 是否仍然有效。Phase 0 的 Nyquist/summary 多次把这些文档关系当作可追溯证据，一旦文档标题或路径改名，自动验证仍会通过，但 traceability 已经断裂。
**Fix:** 在校验脚本里增加引用检查，至少验证相对路径存在；如果要继续依赖 markdown anchor，进一步校验目标文件包含对应标题。例如：

```python
from pathlib import Path

ref = require_scalar(block, "contract_reference", fixture_id)
ref_path, _, anchor = ref.partition("#")
target = (FIXTURE_DIR / ref_path).resolve()
if not target.exists():
    fail(f"{fixture_id} missing reference target: {ref}")
```

---

_Reviewed: 2026-05-29T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
