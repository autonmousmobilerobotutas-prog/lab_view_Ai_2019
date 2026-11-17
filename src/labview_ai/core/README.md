# AI/Core integration

`OfflinePlanner().plan(GenerationRequest(...))` implements the frozen `PlannerPort`.
Import it from `labview_ai.core.planner`. Supported normalized prompt fixtures are
listed in `PROMPTS`; unknown requests, project edits and non-host targets block.
This is template-based planning, not AI inference. `valid` means schema and logical
graph validation only. No executable `.vi` is produced.

Agent C can inject either OfflinePlanner or explicitly configured
`labview_ai.core.ollama.OllamaPlanner(model='already-installed-model')`.
Ollama accepts only the same Add task and canonical graph. It never starts a
service, downloads a model, uses environment proxies, follows redirects, or falls
back silently. HTTP timeouts apply to individual network operations; there are at
most three attempts. Do inference on a UI worker thread.

Agent B can call `labview_ai.core.validation.validate_spec(dict_or_json)` again at
the trust boundary. It returns a detached dictionary or raises `SpecError` with
`code` and an actionable message. Native mapping is explicitly `UNVERIFIED` in
`core.registry.REGISTRY`; it is not the approved native builder registry.

Knowledge exports `SourceMetadata`, `IngestionPort`, `RetrievalPort`, and a bounded
in-memory `MetadataIndex`. These carry metadata only and grant no execution
permission. No documents, weights or binaries are bundled or fetched.

## Implementation and validation plan

1. Write rejection tests, implement bounded strict JSON and frozen-schema checks,
   then semantic ID/port/type/required-wire/driver/cycle/default checks.
2. Test approved Add prompts and fail-closed unsupported requests, then implement
   the fixture planner. Test loopback policy and mocked unavailable/malformed
   responses before implementing bounded optional Ollama inference.
3. Test metadata provenance and rejection, then implement metadata-only interfaces.
4. Run pytest, ruff, compileall and doctor; review owned-path changes, commit,
   push agent/ai-core and request review without merging.

## Known limits and integration dependency

The canonical schema and Add fixture are loaded from the repository relative to
`src`. An installed wheel without those files blocks with SCHEMA_UNAVAILABLE or
FIXTURE_UNAVAILABLE. Lead should package canonical resources and agree their
runtime location; this patch does not change shared packaging or duplicate them.

Free-form natural language, other numeric types/nodes, project editing and myRIO
are unsupported. Text descriptions are inert data, not interpreted instructions.
Windows M0 scripting proof is still required before any native-generation claim.
