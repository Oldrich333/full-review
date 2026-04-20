async_bugs:
  # [async / concurrency]
  AC-1:
    name: fire_and_forget_coroutine
    severity: S1
    blast: SERVICE
    detect: create_task() or equivalent task spawn without await, retained reference, or lifecycle owner
    fix: retain task reference; attach done callback; await during shutdown; surface exceptions
    aliases: [orphan_task, detached_coroutine, missing_task_owner]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-2:
    name: bare_except_swallows_cancellation
    severity: S0
    blast: SYSTEM
    detect: async function catches bare Exception/BaseException or broad except around cancellation boundary
    fix: catch cancellation separately and re-raise before generic error handling
    aliases: [cancelled_error_swallowed, broad_except_in_async]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-3:
    name: blocking_call_inside_async_path
    severity: S0
    blast: SYSTEM
    detect: async function directly calls blocking sleep, synchronous HTTP, filesystem, subprocess, or heavy CPU work
    fix: use async API or offload blocking work to executor/process pool
    aliases: [sync_blocking_in_async, cpu_bound_in_async, event_loop_blocking]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-4:
    name: missing_await_on_coroutine
    severity: S0
    blast: SERVICE
    detect: async function result is used without await so a coroutine object flows through logic
    fix: await the coroutine or make caller synchronous only after refactor
    aliases: [unawaited_coroutine, truthy_coroutine_object]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-5:
    name: async_resource_cleanup_missing
    severity: S1
    blast: SERVICE
    detect: async generator, async context manager, connection, or stream acquired without guaranteed async cleanup
    fix: use async with or finally/await cleanup path; call aclose where required
    aliases: [async_generator_leak, async_context_manager_leak, connection_leak_on_exception]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-6:
    name: read_modify_write_across_await
    severity: S1
    blast: DATA
    detect: shared state is read, awaited, then written without a lock or compare-and-swap
    fix: make critical section atomic with lock, transaction, or CAS
    aliases: [shared_state_race, async_rmw_race]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-7:
    name: shared_mutable_state_without_uniform_lock
    severity: S1
    blast: DATA
    detect: shared dict/object/fields are read and written by concurrent threads/tasks without the same guard
    fix: wrap all access in the same lock or replace with immutable snapshots
    aliases: [shared_dict_read_without_lock, shared_instance_var_across_concurrent_methods, non_atomic_multi_field_mutation]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-8:
    name: bounded_resource_allocation_race
    severity: S1
    blast: SYSTEM
    detect: handler checks bounded pool/capacity and allocates later, allowing concurrent requests to over-allocate
    fix: perform check-and-reserve atomically; track in-flight resources; release in finally
    aliases: [fastapi_sync_handler_thread_pool_policy_race, resource_pool_check_then_allocate]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-9:
    name: uncoordinated_concurrency_limiters
    severity: S1
    blast: SERVICE
    detect: multiple semaphores/slot counters govern the same scarce resource without a single allocator
    fix: centralize allocation and make every path reserve through it
    aliases: [uncoordinated_concurrency_reservations, scheduling_collision_resource_starvation]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-10:
    name: advisory_lock_scope_mismatch
    severity: S1
    blast: DATA
    detect: transaction-scoped advisory lock protects work split across autocommit statements or other connections
    fix: perform all dependent writes in one transaction/connection or use session lock with finally unlock
    aliases: [advisory_lock_transaction_scope_mismatch, multi_connection_create_tag_race]
    discovered_by: taxonomy_cleanup_2026-04-20

  AC-11:
    name: unbounded_lock_wait_or_hold
    severity: S1
    blast: SERVICE
    detect: advisory lock wait or protected section includes unbounded external I/O/retry latency
    fix: set lock timeout and keep lock scope to bounded DB work; precompute external calls outside lock
    aliases: [unbounded_pg_advisory_xact_lock, advisory_lock_held_during_multi_attempt_llm_call]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [error handling / silent failure]
  EH-1:
    name: fail_open_on_guard_error
    severity: S0
    blast: SECURITY
    detect: security, canary, auth, webhook, or policy guard returns permissive result when config/db/error path fails
    fix: fail closed with restrictive default; log at warning/error with context
    aliases: [security_enforcer_fail_open, canary_gate_fails_open_on_db_error, webhook_auth_fail_open_on_missing_secret, security_yaml_fail_open_mcp]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-2:
    name: successful_response_on_failed_side_effect
    severity: S0
    blast: DATA
    detect: webhook/handler catches failure but returns success status so sender/caller will not retry lost work
    fix: return explicit failure or enqueue retry; only acknowledge after durable side effect
    aliases: [webhook_returns_ok_on_failure, return_ok_on_exception]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-3:
    name: effect_success_audit_failure_ignored
    severity: S1
    blast: DATA
    detect: external or real-world operation succeeds but audit/ledger write fails and execution continues silently
    fix: make audit durable before effect or enqueue guaranteed repair and alert
    aliases: [audit_trail_write_failure_not_blocking, audit_trail_before_success_check]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-4:
    name: exception_swallowed_without_observable_signal
    severity: S1
    blast: SERVICE
    detect: except block suppresses auth, provider, monitor, or persistence failure with no actionable log/metric
    fix: log with context and increment health/failure counter; propagate when caller must know
    aliases: [auth_exception_swallowed_no_log, llm_degradation_invisible, embedding_failure_cascade_silent]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-5:
    name: monitor_persistence_failure_makes_monitor_dark
    severity: S0
    blast: OBSERVABILITY
    detect: monitor depends on shadow/sample writes but write failure is debug-only and later reports healthy no-sample state
    fix: track persist failures; escalate when monitor cannot observe its target
    aliases: [canary_enqueue_silent_failure_dark_monitor, dark_monitor]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-6:
    name: error_log_without_traceback
    severity: S2
    blast: OBSERVABILITY
    detect: exception handler logs str(exc) at error level without exc_info or stack trace
    fix: use logger.exception or exc_info=True in error-level exception paths
    aliases: [error_level_log_without_exc_info_loses_traceback]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-7:
    name: none_default_chaining_crash
    severity: S0
    blast: SERVICE
    detect: dict.get(key, {}).get(subkey) assumes explicit None will use default
    fix: coerce with (mapping.get(key) or {}) before nested get
    aliases: [none_dot_get_crash]
    discovered_by: taxonomy_cleanup_2026-04-20

  EH-8:
    name: classifier_string_match_unreachable
    severity: S1
    blast: OBSERVABILITY
    detect: error/status classification branches on formatted message substrings instead of structured type/code
    fix: classify by exception type or structured numeric/status field and test each branch
    aliases: [exception_taxonomy_unreachable_branch, http_status_classified_by_string_prefix]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [process / subprocess]
  PR-1:
    name: subprocess_code_injection
    severity: S0
    blast: SECURITY
    detect: user-controlled value is interpolated into shell, Python -c, psql -c, XML/SOAP, or command string
    fix: avoid generated code/shell strings; use native APIs, list args, escaping, and parameterization
    aliases: [code_injection_via_subprocess_python_c, psql_subprocess_fstring_injection, xml_soap_injection, shell_true_with_string_api]
    discovered_by: taxonomy_cleanup_2026-04-20

  PR-2:
    name: credential_exposed_to_child_process
    severity: S1
    blast: SECURITY
    detect: secret passed in command-line args or broad inherited environment to subprocess
    fix: pass via stdin/secret file/env allowlist scoped to child need
    aliases: [credential_in_process_args, credential_blast_radius_all_brains]
    discovered_by: taxonomy_cleanup_2026-04-20

  PR-3:
    name: untrusted_env_merged_into_subprocess
    severity: S0
    blast: SECURITY
    detect: caller-controlled env dict is merged into subprocess environment without denylist/allowlist
    fix: filter loader/interpreter/shell/resource vars and validate key/value types before merge
    aliases: [untrusted_env_dict_merged_without_denylist, env_override_injection]
    discovered_by: taxonomy_cleanup_2026-04-20

  PR-4:
    name: subprocess_timeout_orphans_descendants
    severity: S0
    blast: SERVICE
    detect: subprocess timeout releases accounting but child or grandchild can continue running
    fix: start new process group; kill process group on timeout; reap and verify descendant termination
    aliases: [subprocess_run_timeout_does_not_kill_child]
    discovered_by: taxonomy_cleanup_2026-04-20

  PR-5:
    name: path_regex_without_realpath_enforcement
    severity: S0
    blast: SECURITY
    detect: executable/path validated only by regex, allowing traversal or symlink retargeting
    fix: reject traversal, resolve realpath, re-check scope, require executable file, pass resolved executable
    aliases: [path_regex_validator_without_realpath_and_executable_check]
    discovered_by: taxonomy_cleanup_2026-04-20

  PR-6:
    name: disk_spool_io_outside_error_boundary
    severity: S1
    blast: OBSERVABILITY
    detect: log spool directory/open/read operations sit outside structured error handling
    fix: wrap setup/write/tail reads and return structured diagnostic with run id
    aliases: [disk_spooled_output_io_outside_try_except]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [state / persistence / atomicity]
  ST-1:
    name: process_local_counter_resets_guard
    severity: S1
    blast: SERVICE
    detect: retry/write/failure/rate counter lives only in process memory and resets on restart
    fix: persist counter or query recent history over a time window
    aliases: [process_local_counter_reset, counter_resets_on_process_restart, task_fail_count_resets_on_restart]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-2:
    name: misleading_transaction_noop
    severity: S0
    blast: DATA
    detect: commit/rollback or transaction-control calls are no-ops due to store implementation or autocommit mode
    fix: implement real transaction semantics or remove misleading API and make writes idempotent
    aliases: [store_commit_rollback_noop, autocommit_makes_transaction_control_noop]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-3:
    name: connection_returned_in_failed_state
    severity: S0
    blast: SYSTEM
    detect: database connection is returned to pool after SQL error without rollback
    fix: rollback before returning connections and test failed transaction recovery
    aliases: [connection_returned_in_failed_state]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-4:
    name: missing_unique_constraint_allows_duplicates
    severity: S1
    blast: DATA
    detect: logical identity lacks database uniqueness so concurrent inserts can create duplicates
    fix: add unique/partial index and ON CONFLICT behavior
    aliases: [missing_unique_constraint_allows_duplicates]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-5:
    name: one_shot_migration_without_safe_resume
    severity: S1
    blast: DATA
    detect: migration/backfill lacks checkpoint, CAS marker, deterministic duplicate handling, or retryable failures
    fix: make idempotent; lock marker; checkpoint progress; mark only definitive successes done
    aliases: [one_shot_migration_no_checkpoint, one_shot_migration_marker_without_cas, processed_ids_marks_failure_as_done]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-6:
    name: write_time_filter_without_backfill
    severity: S0
    blast: DATA
    detect: new write-time filter/redirect does not repair legacy rows that bypass the rule
    fix: ship one-shot backfill and gate downstream phases on completion
    aliases: [write_time_filter_no_retroactive_backfill]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-7:
    name: partial_multi_step_write_no_rollback
    severity: S1
    blast: DATA
    detect: multi-step persistence mutates several records/fields and can leave partial state on exception
    fix: wrap in transaction or compensate/rollback; use idempotent create-or-update
    aliases: [partial_concentration_no_rollback]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-8:
    name: atomic_write_handles_only_os_errors
    severity: S1
    blast: DATA
    detect: atomic file write catches OSError but serializer TypeError/ValueError leaks temp files and bypasses failure counters
    fix: catch serializer errors, clean temp file, increment failure counters before logging
    aliases: [atomic_write_catches_osoerror_but_not_serializer_errors]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-9:
    name: load_time_sanitization_persists_data_loss
    severity: S1
    blast: DATA
    detect: startup load drops unparsable persisted entries then writes sanitized state back to disk
    fix: make load read-only; summarize drops; backup before required rewrite and abort if backup fails
    aliases: [load_time_auto_persist_silently_destroys_unparsed_entries]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-10:
    name: cache_or_index_stale_after_mutation
    severity: S1
    blast: DATA
    detect: derived index/cache/search vector is not refreshed after content, data, or bulk writes change
    fix: set dirty flag or refresh derived state on every relevant mutation
    aliases: [idf_index_stale_after_bulk_write, data_change_no_reembed, tsv_not_updated_on_data_only_change]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-11:
    name: unbounded_cache_without_eviction
    severity: S1
    blast: SERVICE
    detect: module/global cache grows without TTL, size cap, or eviction policy
    fix: use bounded LRU/TTL cache and expose size metrics
    aliases: [embedding_cache_unbounded_growth]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-12:
    name: permanent_failure_cache_without_ttl
    severity: S1
    blast: SERVICE
    detect: failed lookup/resource key is cached for process lifetime after transient failure
    fix: store failure timestamp and retry after TTL; log recovery
    aliases: [permanent_failure_cache_no_ttl]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-13:
    name: circuit_breaker_state_not_durable
    severity: S1
    blast: SERVICE
    detect: circuit breaker state is in memory only and restart closes an open circuit
    fix: persist state transitions and restore on init
    aliases: [circuit_breaker_state_not_persisted]
    discovered_by: taxonomy_cleanup_2026-04-20

  ST-14:
    name: non_idempotent_external_write
    severity: S1
    blast: DATA
    detect: external write operation has no operation fingerprint/dedup guard, so retry/re-run repeats effect
    fix: compute idempotency key and reject recent identical operations
    aliases: [non_idempotent_write_operation, webhook_no_deduplication]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [config / schema / contracts]
  CF-1:
    name: config_shadowed_by_hardcoded_constant
    severity: S0
    blast: CONFIG
    detect: config/env value exists but code uses duplicated hardcoded constant instead
    fix: read config at initialization and reserve constants for defaults only
    aliases: [config_field_shadowed_by_hardcoded_constant, env_var_in_docker_but_code_uses_hardcoded]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-2:
    name: config_defined_never_consumed
    severity: S1
    blast: CONFIG
    detect: field exists in config model/source but has no downstream reads
    fix: wire field to consumer or remove it from schema and docs
    aliases: [config_field_defined_never_consumed]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-3:
    name: config_propagation_chain_broken
    severity: S0
    blast: CONFIG
    detect: loaded config value is not passed through constructor/factory to the component that needs it
    fix: trace yaml/env to model to constructor to usage and close gaps
    aliases: [config_propagation_chain_broken]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-4:
    name: semantic_constant_divergence
    severity: S0
    blast: SERVICE
    detect: two constants/defaults/model fields represent same concept with different values
    fix: centralize constant/default and import from one owner
    aliases: [dual_constants_same_semantic_different_values, validator_regex_rejects_its_own_default_constant]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-5:
    name: empty_value_collapses_to_default
    severity: S1
    blast: DATA
    detect: falsy but intentional config value such as empty list/string is treated as absent
    fix: distinguish None from empty values in fallback logic
    aliases: [empty_list_falsiness_fallback_to_default, empty_string_as_path]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-6:
    name: pydantic_extra_ignore_drops_typos
    severity: S1
    blast: CONFIG
    detect: Pydantic/config model ignores unknown keys so misspelled config silently disappears
    fix: set extra=forbid or validate unknown keys at load time
    aliases: [pydantic_extra_ignore_drops_typos]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-7:
    name: tool_schema_handler_contract_mismatch
    severity: S1
    blast: DATA
    detect: tool schema defaults/params differ from handler signature or handler ignores declared parameter
    fix: generate schema from handler or contract-test declared params/defaults
    aliases: [tool_schema_default_mismatch, tool_param_silently_ignored, handler_param_not_in_schema]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-8:
    name: callee_contract_assumption_mismatch
    severity: S1
    blast: SERVICE
    detect: caller handles callee as if it raises/returns a shape that callee does not actually provide
    fix: read callee contract; branch on actual return type; add contract tests
    aliases: [callee_signature_mismatch_try_except_dead, pipeline_return_contract_mismatch]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-9:
    name: docstring_or_prompt_contract_drift
    severity: S2
    blast: DATA
    detect: docstring/prompt/tool description states behavior, limits, or return shape that code no longer enforces
    fix: update docs with code changes and grep stated rules for implementation gates
    aliases: [docstring_contradicts_implementation_post_fix, prompt_code_numeric_divergence, prompt_only_enforcement_no_code_gate]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-10:
    name: sdk_or_external_constant_assumed_current
    severity: S1
    blast: COST
    detect: code relies on third-party pricing/rate/SDK semantics without checking current docs/source
    fix: verify against official source during review and document refresh date/actual semantics
    aliases: [external_constants_stale_vs_live, sdk_param_semantics_assumed]
    discovered_by: taxonomy_cleanup_2026-04-20

  CF-11:
    name: serializer_object_shape_mismatch
    severity: S1
    blast: SERVICE
    detect: third-party/model object is serialized as dict/json without converting to plain data
    fix: use model_dump/to_dict or explicit adapter before serialization
    aliases: [litellm_object_serialization, pydantic_v1_deprecated]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [validation / data correctness]
  VS-1:
    name: sqlalchemy_python_boolean_operator
    severity: S0
    blast: DATA
    detect: SQLAlchemy column expression is evaluated with Python not/is operators instead of SQL expression API
    fix: use SQLAlchemy operators such as ~expr, is_(None), is_not(None), == False where appropriate
    aliases: [sqlalchemy_python_not_operator, sqlalchemy_is_not_none]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-2:
    name: raw_sql_string_interpolation
    severity: S0
    blast: SECURITY
    detect: f-string/format/concatenation builds SQL passed to execute/raw query
    fix: use parameterized query with placeholders and params tuple
    aliases: [sql_fstring_injection, sql_no_parameterization]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-3:
    name: hardcoded_operational_cap_truncates_dataset
    severity: S0
    blast: DATA
    detect: magic max/limit/default caps a real-world entity set without pagination or config
    fix: remove cap, make configurable, or implement complete pagination loop
    aliases: [hardcoded_operational_cap_in_function_default, shopware_no_pagination_500_cap, query_max_results_cap_on_mission_dispatch]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-4:
    name: authoritative_scope_not_discovered
    severity: S1
    blast: DATA
    detect: code hardcodes language/scope/entity lists instead of querying platform or authoritative source
    fix: discover active scope from authoritative API/sitemap and cache briefly if needed
    aliases: [language_list_hardcoded_not_from_sales_channel, scope_enumeration_instead_of_authoritative_source]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-5:
    name: currency_or_unit_mismatch
    severity: S1
    blast: DATA
    detect: financial/metric comparison combines values in different currencies or units
    fix: normalize units at pipeline boundary and carry unit/currency metadata
    aliases: [currency_mismatch_cross_market_comparison]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-6:
    name: market_or_tenant_context_missing
    severity: S1
    blast: DATA
    detect: task/item/action lacks market/project/tenant context needed to interpret or isolate it
    fix: include explicit context field in stored item and prompt/task string
    aliases: [market_context_missing_from_agent_task, project_id_inherited_not_explicit_in_brain_spawn]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-7:
    name: regex_extracts_wrong_text_boundary
    severity: S1
    blast: DATA
    detect: regex captures too much/too little or rejects valid syntax because character class/boundary is wrong
    fix: use grammar-aware parser or bounded non-greedy regex with post-trim and tests
    aliases: [re_eqn_env_rejects_real_latex, doi_url_trailing_punctuation_captured, ent_regex_captures_whole_sentences]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-8:
    name: byte_cap_uses_character_slice
    severity: S1
    blast: DATA
    detect: byte limit is checked with encoded length but truncation slices characters, exceeding cap with multibyte text
    fix: truncate by encoded bytes while preserving UTF-8 boundary
    aliases: [source_cap_character_truncation_for_multibyte]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-9:
    name: classification_order_premature_match
    severity: S1
    blast: DATA
    detect: severity/status classifier checks broad lower-priority cases before higher-priority cases
    fix: order predicates from most severe/specific to least and test overlapping cases
    aliases: [classify_severity_ordering_bug]
    discovered_by: taxonomy_cleanup_2026-04-20

  VS-10:
    name: unbounded_score_combined_with_bounded_score
    severity: S0
    blast: DATA
    detect: ranking combines unbounded score with bounded score without per-query normalization
    fix: normalize each component to comparable range before weighted sum
    aliases: [unbounded_score_linear_combo]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [retry / HTTP]
  RT-1:
    name: external_connector_no_retry_or_circuit_breaker
    severity: S1
    blast: SERVICE
    detect: HTTP/API connector makes single attempt without backoff, retry, or circuit breaker
    fix: add bounded retries with backoff and circuit breaker around transient failures
    aliases: [no_retry_no_circuit_breaker_on_connector]
    discovered_by: taxonomy_cleanup_2026-04-20

  RT-2:
    name: hot_path_retry_asymmetry
    severity: S0
    blast: DATA
    detect: query/hot path lacks retry/fallback while similar document/cold path has resilience
    fix: apply same retry/fallback policy to equivalent critical paths
    aliases: [embed_query_no_retry]
    discovered_by: taxonomy_cleanup_2026-04-20

  RT-3:
    name: retry_sleep_coupled_to_poll_cadence
    severity: S1
    blast: SERVICE
    detect: transient retry sleep reuses long polling interval and hides failure for hours
    fix: cap retry sleep independently and respect outer timeout deadline
    aliases: [transient_retry_sleep_inherits_main_cadence]
    discovered_by: taxonomy_cleanup_2026-04-20

  RT-4:
    name: network_partition_no_local_degraded_state
    severity: S1
    blast: SYSTEM
    detect: loss of network breaks work and alert channel, leaving service silently paused
    fix: record local degraded state/health endpoint and alert on recovery
    aliases: [network_partition_silent_pause]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [observability]
  OB-1:
    name: cost_metric_not_aggregated_or_alerted
    severity: S2
    blast: COST
    detect: per-call/session cost exists but is not summed, stored, budgeted, or reported
    fix: aggregate by session/day/project and alert on budget thresholds
    aliases: [brain_cost_usd_not_aggregated, background_maintenance_llm_no_budget]
    discovered_by: taxonomy_cleanup_2026-04-20

  OB-2:
    name: approval_or_alert_delivery_unconfirmed
    severity: S1
    blast: OBSERVABILITY
    detect: approval/alert artifact is created but message delivery failure is not confirmed/escalated
    fix: store delivery id/status and escalate when send fails or remains unseen
    aliases: [telegram_approval_delivery_not_confirmed]
    discovered_by: taxonomy_cleanup_2026-04-20

  OB-3:
    name: health_endpoint_does_not_check_dependencies
    severity: S1
    blast: OBSERVABILITY
    detect: health endpoint returns ok without checking critical dependencies or degradation signals
    fix: check database, queue, disk, external services, and return degraded details
    aliases: [health_endpoint_always_ok]
    discovered_by: taxonomy_cleanup_2026-04-20

  OB-4:
    name: emit_type_not_registered_downstream
    severity: S1
    blast: OBSERVABILITY
    detect: producer emits type/tag/event that downstream allowlist/router/handler never consumes
    fix: grep downstream registrations for every new emit type and add route or emit registered type
    aliases: [crisis_alert_type_not_in_fastpath_allowlist, emit_handler_chain_type_registration_mismatch, connector_none_tools_listed]
    discovered_by: taxonomy_cleanup_2026-04-20

  OB-5:
    name: shadow_log_cannot_measure_correctness
    severity: S1
    blast: OBSERVABILITY
    detect: rollout monitor claims precision/recall from unlabeled shadow logs
    fix: separate divergence metrics from labeled correctness evaluation
    aliases: [shadow_log_cannot_measure_precision]
    discovered_by: taxonomy_cleanup_2026-04-20

  OB-6:
    name: unsearchable_or_dropped_tags
    severity: S0
    blast: DATA
    detect: tags are silently dropped or canonicalization removes search/attribution labels
    fix: use namespaced canonical tags and runtime probe that written tags survive
    aliases: [canonical_tags_bare_strings_dropped_silently]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [lifecycle / status transitions]
  LC-1:
    name: state_machine_transient_status_without_reaper
    severity: S1
    blast: OBSERVABILITY
    detect: new non-terminal status has no retry, TTL, escalation, or operator recovery path
    fix: add reaper/TTL/escalation or make status terminal with error-level signal
    aliases: [new_pending_status_without_reaper_or_escalation, consult_blocked_forever]
    discovered_by: taxonomy_cleanup_2026-04-20

  LC-2:
    name: queue_claim_without_heartbeat
    severity: S1
    blast: SERVICE
    detect: long-running queue claim can expire and be reclaimed while original worker still runs
    fix: add heartbeat and verify claim token on completion
    aliases: [claim_token_missing_heartbeat]
    discovered_by: taxonomy_cleanup_2026-04-20

  LC-3:
    name: queue_max_attempts_zombie
    severity: S0
    blast: DATA
    detect: item reaches max attempts but lacks DLQ reason and becomes permanently unclaimable
    fix: auto-DLQ at max attempts and log/alert transition
    aliases: [max_attempts_silent_zombie]
    discovered_by: taxonomy_cleanup_2026-04-20

  LC-4:
    name: dependency_failure_not_propagated
    severity: S1
    blast: SERVICE
    detect: dependent work waits forever or proceeds after prerequisite failure/DLQ without explicit policy
    fix: model dependency outcome policy and cascade block/fail/proceed intentionally
    aliases: [no_cascade_failure_for_dependent_missions, dependency_subquery_exists_vs_all]
    discovered_by: taxonomy_cleanup_2026-04-20

  LC-5:
    name: destructive_dependency_override
    severity: S0
    blast: DATA
    detect: timeout/override deletes dependency metadata needed for ordering and audit
    fix: preserve original dependency and add explicit override flag/reason
    aliases: [dependency_override_destroys_chain]
    discovered_by: taxonomy_cleanup_2026-04-20

  LC-6:
    name: mission_or_job_status_race
    severity: S1
    blast: DATA
    detect: dispatcher/reviewer/worker can concurrently modify status causing duplicate dispatch or stale transition
    fix: use versioned CAS transition and idempotent completion
    aliases: [mission_dispatch_races_with_outcome_review, claim_subquery_lock_gap]
    discovered_by: taxonomy_cleanup_2026-04-20

  LC-7:
    name: recursive_work_creation_unbounded
    severity: S1
    blast: SERVICE
    detect: worker can recursively enqueue/propose more work with no depth/count/backpressure limit
    fix: cap pending count/depth and require escalation above threshold
    aliases: [recursive_mission_creation_no_depth_limit]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [polymorphism / dispatch]
  PD-1:
    name: return_value_discarded_at_dispatch
    severity: S0
    blast: DATA
    detect: dispatcher ignores callee return and records success/outcome independently
    fix: capture return, validate status, and propagate errors to outcome
    aliases: [return_value_discarded_at_dispatch]
    discovered_by: taxonomy_cleanup_2026-04-20

  PD-2:
    name: direct_dispatch_bypasses_guarded_handler
    severity: S0
    blast: SECURITY
    detect: alternate dispatch path constructs connector/handler directly and skips central guard/audit policy
    fix: route all dispatch through guarded handler interface
    aliases: [direct_dispatch_bypasses_governance]
    discovered_by: taxonomy_cleanup_2026-04-20

  PD-3:
    name: policy_checked_on_list_not_call
    severity: S0
    blast: SECURITY
    detect: tool/policy filter applies when listing capabilities but not when executing call
    fix: enforce allowlist at call dispatch and initialize policy lazily before first call
    aliases: [tool_call_enforcement_only_at_list, tool_call_before_list_allows_all]
    discovered_by: taxonomy_cleanup_2026-04-20

  PD-4:
    name: new_function_created_never_wired
    severity: S0
    blast: ARCHITECTURE
    detect: new function/class/transform is defined but no hot-path call site invokes it
    fix: wire into call chain or delete; verify via call graph/grep and runtime smoke test
    aliases: [function_created_never_called, transform_layer_missing, design_spec_not_propagated]
    discovered_by: taxonomy_cleanup_2026-04-20

  PD-5:
    name: new_connector_per_operation
    severity: S2
    blast: SERVICE
    detect: connector/authenticated client is created per call instead of reused for a session/lifecycle
    fix: cache connector per session or inject shared factory with lifecycle cleanup
    aliases: [new_connector_per_tool_call]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [governance / guard]
  GV-1:
    name: approval_requirement_cosmetic
    severity: S1
    blast: SECURITY
    detect: approval level/rule is recorded or described but not enforced before execution
    fix: add pre-execution approval gate and audit denial path
    aliases: [approval_level_cosmetic_not_enforced, autonomy_phase_not_enforced_at_tool_layer]
    discovered_by: taxonomy_cleanup_2026-04-20

  GV-2:
    name: rollback_metadata_has_no_executor
    severity: S0
    blast: DATA
    detect: rollback command/old value is stored but no automatic/manual execution path reads it
    fix: implement rollback trigger or remove misleading rollback field
    aliases: [rollback_command_stored_never_executed]
    discovered_by: taxonomy_cleanup_2026-04-20

  GV-3:
    name: security_method_never_called
    severity: S0
    blast: SECURITY
    detect: security enforcement method exists but has zero call sites in hot execution paths
    fix: wire enforcement into spawn/dispatch/output paths and test denial
    aliases: [security_method_never_called]
    discovered_by: taxonomy_cleanup_2026-04-20

  GV-4:
    name: security_policy_file_not_monitored
    severity: S1
    blast: SECURITY
    detect: policy/security file is loaded once and later deletion/modification is undetected
    fix: periodically verify checksum/mtime and alert on change
    aliases: [security_file_no_integrity_monitoring]
    discovered_by: taxonomy_cleanup_2026-04-20

  GV-5:
    name: playbook_auto_promotion_without_external_anchor
    severity: S0
    blast: ARCHITECTURE
    detect: agent-generated rules auto-promote into durable policy without operator approval or drift guard
    fix: require explicit approval for rule promotion and monitor distribution drift
    aliases: [self_reinforcing_drift_via_auto_promotion]
    discovered_by: taxonomy_cleanup_2026-04-20

  GV-6:
    name: self_review_not_independent
    severity: S1
    blast: ARCHITECTURE
    detect: same agent implements, tests, and reviews feature, missing integration or observability gaps
    fix: run independent reviewers/tests with fresh context for risky changes
    aliases: [codex_self_review_blind_to_own_integration_gaps, tests_authored_by_same_agent_pass_buggy_implementation, self_review_blindspot_confirmed_second_round_same_packet]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [architecture / cross-file drift]
  ARC-1:
    name: duplicate_logic_across_files
    severity: S2
    blast: ARCHITECTURE
    detect: same utility/business logic is implemented in multiple places and can drift
    fix: extract shared owner and import everywhere
    aliases: [duplicate_logic_across_files]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-2:
    name: god_object_mixes_domains
    severity: S2
    blast: ARCHITECTURE
    detect: single class/module owns many unrelated domains and thousands of lines/methods
    fix: decompose by domain with shared interfaces
    aliases: [god_object_tool_handler]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-3:
    name: hardcoded_instance_identifier
    severity: S1
    blast: CONFIG
    detect: tenant/platform-specific UUID/id/model name is hardcoded in source
    fix: load from config or discover from authoritative API
    aliases: [hardcoded_uuid_shopware_instance_specific, hardcoded_model_name]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-4:
    name: self_referential_data_feedback_loop
    severity: S2
    blast: ARCHITECTURE
    detect: system writes generated output then reads it as its own input without source separation
    fix: separate read/write phases and require explicit source filters
    aliases: [self_referential_data_loop]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-5:
    name: dead_artifact_type_or_metadata_no_consumer
    severity: S0
    blast: ARCHITECTURE
    detect: data/artifact/metadata is written for a future consumer that does not exist or never queries it
    fix: ship consumer and smoke test before enabling producer, or remove write
    aliases: [artifact_type_written_never_queried, pending_metadata_dead_letter_no_consumer]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-6:
    name: cap_or_window_divergence_between_pipeline_stages
    severity: S0
    blast: DATA
    detect: upstream ledger/check sees a larger or different data window than downstream model/action
    fix: align windows/caps and record extracted byte/count metadata
    aliases: [cap_divergence_ledger_vs_llm_input]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-7:
    name: truncation_flag_short_circuits_future_recompute
    severity: S0
    blast: DATA
    detect: idempotency guard treats prior truncation as permanent success and skips recompute after source changes
    fix: base idempotency on current source/check only, not prior truncation flag
    aliases: [digest_truncated_flag_permanent_short_circuit]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-8:
    name: fresh_worker_lacks_cross_batch_context
    severity: S1
    blast: ARCHITECTURE
    detect: fresh stateless worker lacks session/project summary needed to avoid duplicate or conflicting work
    fix: inject compact session summary and maintain it on a cadence
    aliases: [fresh_spawn_without_session_summary_loses_cross_batch_context]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-9:
    name: destructive_merge_loses_source_identity
    severity: S1
    blast: DATA
    detect: merge operation collapses multiple source artifacts into one synthetic result and deprecates originals
    fix: preserve sources and create separate synthesis artifact with provenance
    aliases: [merge_as_destructive_operation]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-10:
    name: llm_facing_content_uses_prose_or_imperatives
    severity: S1
    blast: SERVICE
    detect: LLM-facing playbooks use prose filler or rigid imperatives that replace reasoning with checklist behavior
    fix: use structured fields describing situation, tendency, rationale, and tradeoff
    aliases: [prose_filler_in_llm_facing_content, imperative_instructions_downgrade_llm_intelligence]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-11:
    name: llm_prompt_uses_numeric_threshold_as_reasoning_task
    severity: S1
    blast: DATA
    detect: LLM prompt asks model to apply exact percentage/similarity thresholds instead of tool-computed values
    fix: have tools compute numeric shape and let LLM reason over qualitative structured fields
    aliases: [percentage_thresholds_force_llm_emulate_calculator]
    discovered_by: taxonomy_cleanup_2026-04-20

  ARC-12:
    name: llm_summary_verified_only_by_regex
    severity: S2
    blast: DATA
    detect: LLM-generated summary is treated as safe because regex finds protected literals, missing semantic drift
    fix: document regex limits; use semantic judge/human review for high-stakes summaries
    aliases: [llm_summary_verification_regex_not_semantic]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [security-specific]
  SEC-1:
    name: prompt_injection_from_untrusted_content
    severity: S1
    blast: SECURITY
    detect: untrusted KG/user/web content is injected into prompt that persists model output
    fix: mark content as untrusted data with delimiters and trust-boundary instructions; validate output
    aliases: [kg_content_injected_into_prompt_unsanitized, skill_spec_kg_poisoning, llm_prompt_injection_via_untrusted_data]
    discovered_by: taxonomy_cleanup_2026-04-20

  SEC-2:
    name: api_key_in_url
    severity: S0
    blast: SECURITY
    detect: API key/token/secret is sent in URL query parameters
    fix: move secret to header/body channel supported by provider and scrub logs
    aliases: [api_key_in_url_query_param]
    discovered_by: taxonomy_cleanup_2026-04-20

  SEC-3:
    name: hardcoded_secret_in_source
    severity: S0
    blast: SECURITY
    detect: API key/token/secret literal is committed in source code
    fix: move to env/secret manager and rotate exposed value
    aliases: [hardcoded_api_key_in_source]
    discovered_by: taxonomy_cleanup_2026-04-20

  SEC-4:
    name: unguarded_numeric_shell_interpolation
    severity: S1
    blast: SECURITY
    detect: user-supplied numeric parameter is interpolated into command without coercion/bounds
    fix: coerce to int and bounds-check before interpolation or avoid shell entirely
    aliases: [unguarded_int_in_shell_command]
    discovered_by: taxonomy_cleanup_2026-04-20

  SEC-5:
    name: tenant_isolation_missing_in_storage
    severity: S0
    blast: SECURITY
    detect: shared table/storage/log path lacks project/tenant discriminator while multiple tenants can coexist
    fix: add tenant key to schema/path and filter every query/write by tenant
    aliases: [edges_table_missing_project_id, shared_log_dir_hardcoded_to_one_tenant_accepting_many]
    discovered_by: taxonomy_cleanup_2026-04-20

  SEC-6:
    name: weak_time_based_token_entropy
    severity: S2
    blast: SECURITY
    detect: approval/auth token derives only from predictable IDs/action/timestamp and truncated hash
    fix: include cryptographic random nonce/uuid independent of wall time
    aliases: [approval_token_entropy_collision]
    discovered_by: taxonomy_cleanup_2026-04-20

  # [budget / cost]
  BU-1:
    name: auto_recall_or_embedding_on_trivial_work
    severity: S1
    blast: COST
    detect: automatic recall/embedding runs on every spawn/request including trivial work
    fix: add skip flag or short-TTL cache keyed by task and agent type
    aliases: [auto_recall_on_every_spawn_including_trivial]
    discovered_by: taxonomy_cleanup_2026-04-20

  BU-2:
    name: background_llm_budget_uncoordinated
    severity: S1
    blast: COST
    detect: multiple maintenance jobs call LLM independently without shared budget or mutual exclusion
    fix: centralize maintenance LLM budget and throttle per hour/day
    aliases: [background_maintenance_llm_no_budget]
    discovered_by: taxonomy_cleanup_2026-04-20
