# STRIDE Threat Model Assessment - Shopping Assistant Agent

This document evaluates the security posture of the `shopping-assistant` agent codebase based on the STRIDE Threat Modeling methodology.

---

## 1. System Boundaries & Data Flow
* **Entry Points**: 
  * Prompt interactions from the client via the root workflow `App` wrapper.
  * Tool calls targeting the `redeem_promo_code` tool exposed to the `shopping_assistant` `Agent`.
* **State / Data Storage**:
  * Simulated database in memory: `ACTIVE_PROMO_CODES` (dictionary mapping active codes to values).
  * State tracking in memory: `USED_PROMO_CODES` (set mapping already used codes).
* **Dependencies**:
  * Google ADK 2.0 and Vertex AI (Gemini 1.5 Flash / `gemini-flash-latest`).

---

## 2. STRIDE Evaluation

| Threat Pillar | Vulnerability Check | Assessment & Findings | Mitigation / Status |
| :--- | :--- | :--- | :--- |
| **Spoofing** | Are caller identity boundaries verified before executing sensitive tool logic? | **Medium Risk**. Currently, `redeem_promo_code` executes purely on string match without checking user identity or session scope. | In this prototype mode, execution is unauthenticated. For production, register user IDs to bind promo state to specific users. |
| **Tampering** | Can users manipulate data flows, parameters, or underlying state? | **Low Risk**. Users can input any string value to `redeem_promo_code`, but checks against `ACTIVE_PROMO_CODES` and `USED_PROMO_CODES` restrict execution to predefined values. | Pre-commit rules and schema verification tools enforce code standards. |
| **Repudiation** | Are critical transactions securely logged? | **Low Risk**. Action is logged dynamically through ADK logging mechanisms. | BigQuery analytics plugin and cloud logger can track code uses in production. |
| **Information Disclosure** | Are we risking leakage of PII, internal tokens, or raw stack traces? | **Low Risk**. No secrets are hardcoded in the codebase. Credentials use Google Application Default Credentials. | Custom Semgrep scanner rules are configured via pre-commit to check for key prefixes (`AIzaSy`). |
| **Denial of Service** | Are there rate limits on expensive database or LLM queries? | **Low Risk**. Local state storage operations (`set.add()`) are extremely cheap. | Gemini Flash models have standard rate-limiting controls on the GCP integration layer. |
| **Elevation of Privilege** | Can an unauthenticated user bypass access control to reach privileged tool actions? | **Low/Medium Risk**. No execution of system shells exists inside the codebase. | Custom execution block rules (`hooks.json` intercepting `run_command` via `validate_tool_call.py`) prevent malicious subprocess execution. |

---

## 3. Recommended Security Fixes
1. **Tool Parameter Verification**: Ensure input parameters are sanitized (already done via `.strip().upper()`).
2. **State Scoping**: Wrap in-memory sets in a session-aware context (e.g. using `agent_platform_sessions`) once moving out of prototype mode to prevent state leaks across different customer requests.
