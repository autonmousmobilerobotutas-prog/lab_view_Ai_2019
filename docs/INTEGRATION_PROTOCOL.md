# Local Python ↔ LabVIEW bridge protocol

## MVP transport

Use atomic, versioned **file jobs** rather than raw Python COM calls or arbitrary subprocess instructions. Python writes approved specs; a LabVIEW dispatcher polls the input folder, validates manifest and delegates to Builder.vi.

~~~text
workspace/
  requests/<job_id>/job.json
  requests/<job_id>/spec.json
  staging/<job_id>/
  generated/<job_id>/<safe_name>.vi
  results/<job_id>/result.json
  logs/<job_id>/builder.log
~~~

## Job envelope

~~~json
{
  "protocol_version": "1.0",
  "job_id": "11111111-1111-4111-8111-111111111111",
  "action": "generate_vi",
  "approved": true,
  "requested_target": "host",
  "spec_relative_path": "requests/11111111-1111-4111-8111-111111111111/spec.json",
  "registry_revision": "local-registry-v1"
}
~~~

Only paths relative to workspace are permitted. Reject .., absolute paths, symbolic links leaving the root, unknown extensions and request IDs mismatching the directory.

## Result envelope

~~~json
{
  "protocol_version": "1.0",
  "job_id": "11111111-1111-4111-8111-111111111111",
  "state": "completed",
  "validation_level": "LABVIEW_LOADABLE",
  "artifacts": ["generated/11111111-1111-4111-8111-111111111111/Add_Two_Numbers.vi"],
  "diagnostics": []
}
~~~

## State lifecycle

draft → spec_valid → approved → queued → building → native_check → completed OR failed. Cancellation is allowed for queued jobs and best-effort for active builds, not an emergency stop.

Use temp + rename; maintain per-job leases, completion markers and unique IDs. Repeated job IDs must not duplicate writes. On crash, reconcile partial artifacts before retry; quarantine incomplete results. Do not confuse file existence with successful native validation.
