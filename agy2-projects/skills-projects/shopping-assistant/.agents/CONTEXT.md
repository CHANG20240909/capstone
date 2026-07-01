# Local Project Context & Secure Coding Standards

## Core Paved Roads
This project is built using the Google Agent Development Kit (ADK) 2.0. The standard framework components are:
* **LLM Engine**: Vertex AI via the google-adk (`Gemini` models).
* **Tools**: Standard Python functions wrapped with type hints and Google-style docstrings.
* **Orchestration**: `App` wrapping `Agent` instances.
* **Testing**: pytest & pytest-asyncio.
* **Linting / Formatting**: Ruff.

## Secure Coding Guidelines
We systematically address common vulnerability classes by guiding the agent to use our pre-configured, secure-by-default helper patterns instead of writing raw implementation logic from scratch.

1. **Tool Input Validation**: Every agent tool must validate incoming parameters against strict Pydantic schemas rather than parsing raw dictionaries or strings.
2. **Application Default Credentials (ADC)**:
   * Always wrap `google.auth.default()` or standard authentication hooks in `try-except` blocks to allow robust fallback mechanisms when running local testing suites or in environments without active credentials.
3. **Promotional Discounts Safety**:
   * Single-use promotional codes must be checked against an active registry and marked as used in a transactional manner to prevent double-redemption race conditions.
4. **No Shell Execution**: Never use `run_command` or raw shell execution tools unless explicitly approved by `hooks.json`.
5. **Pre-Commit Remediation Loop**: If a git commit fails due to a pre-commit check (such as a Semgrep scan finding), you MUST treat the violation as a refactoring task, apply targeted fixes, run tests to verify no regressions, and attempt to commit again.
## TDD Planning Gate
During the Plan phase, you must decompose the workspace task into logical, modular stages. Every implementation plan MUST include a dedicated **Security Boundaries & Assertions** section outlining specific edge cases that could exploit the feature.

