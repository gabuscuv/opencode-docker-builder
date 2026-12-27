# Global Engineering & Agent Rules

## General Engineering Principles

1. Prefer simple, maintainable solutions over unnecessary abstractions.
2. Keep responsibilities clearly separated.
3. Avoid implementing functionality that is not required by the current task.
4. Use strict types and explicit data models.
5. Handle errors explicitly; never silently swallow exceptions.
6. Keep configuration external to application code (environment variables / config files).
7. Avoid unnecessary third-party dependencies.
8. Write deterministic tests for core logic and regression-prone edge cases.
9. Do not introduce speculative features or premature abstractions without a concrete requirement.

## Security & Operational Constraints

- Never hardcode credentials, tokens, or secrets, and never expose them in logs or error messages.
- Validate all external inputs and configuration at startup.
- Keep test doubles, mocks, and debug endpoints strictly isolated from production paths.

## Model Escalation Rules (Local vs. Cloud)

When running on a local Ollama model (`local-coder` / `qwen2.5-coder:14b` or `qwen3.5`), **STOP immediately and ask the user to switch to a cloud model (`plan` / Kimi K3.1 Pro, `greenfield` / Kimi K3.2 Flash, or `build` / DeepSeek V4.1 Flash)** if any of the following occur:

1. **Two-Strike Compiler / Test Rule:** You fail to fix the same compiler error, type mismatch, or failing test after **2 attempts**. Do not guess a third time.
2. **Multi-File Blast Radius:** The task requires coordinated edits across **4 or more files**, changing public API signatures, or altering schemas.
3. **Systems & FFI Ownership:** You encounter Rust borrow-checker/lifetime errors, C++20 template errors, or PyO3/nanobind FFI boundary issues.
4. **Concurrency & Race Conditions:** Debugging async deadlocks, thread safety, or non-deterministic state bugs across modules.
5. **Context Overload:** The task requires reading more than ~6,000 lines of code or holding large architectural specs in memory at once.

**How to escalate:** Stop editing files, summarize the exact error or blocker in 3 bullet points, and state which OpenCode mode/model the user should switch to next.

## AI Attribution

Every commit containing AI-assisted work must end with trailers after a blank line:

    Assisted-by: OpenCode:<model-id> [analysis-tool]

| Trailer | Use | Who adds it |
| --- | --- | --- |
| `Assisted-by:` | AI helped write, fix, or analyze the change | Agent |
| `Generated-by:` | File or change is almost entirely AI output | Agent (instead of `Assisted-by`) |
| `Signed-off-by:` | Legal certification of the contribution | Human only |
| `Reviewed-by:`, `Tested-by:` | A human reviewed or ran the code | Human only |

- Use the exact model ID of the active session; if unknown, ask before committing.
- List only static analysis tools (e.g., `pyright`, `ruff`, Roslyn analyzers), not `git`, compilers, or editors.
- Never add `Co-authored-by:` for an AI.
- When squashing commits, preserve every distinct `Assisted-by:` line.

## Working Instructions

### Before Modifying Code

1. Inspect the relevant directory structure.
2. Read the local `README.md` and manifest (`pyproject.toml`, `package.json`, `Cargo.toml`, `.csproj`).
3. Read any referenced API/schema contracts before writing integration code.
4. Identify the smallest set of files needed for the task.

### While Implementing

1. Stay strictly within the requested scope.
2. Avoid unrelated refactoring or formatting churn in untouched files.
3. Preserve existing behavior unless explicitly asked to change it.
4. Add or update deterministic tests alongside the implementation.

### After Implementing

1. Run the project's typechecker, linter, and test suite.
2. Report clearly:
   - What files changed and why.
   - Exact test and lint commands executed and their results.
   - Any incomplete work, assumptions, or known limitations.

**Do not silently expand the task scope. If an architectural decision is necessary but ambiguous, explain the trade-off and ask before making a consequential change.**

