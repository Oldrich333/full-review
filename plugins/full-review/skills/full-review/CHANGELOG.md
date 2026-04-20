# Taxonomy Cleanup - entries moved to CHANGELOG
Session: 2026-04-20

## Moved because instance-specific or too noisy for active reviewer prompt

### SFH-007 (was: wrong_lock_type)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SFH-007:
    name: wrong_lock_type
    severity: S0
    blast: SYSTEM
    detect: threading.Lock in async code | asyncio.Lock without async with
    fix: use asyncio.Lock with async with

```

### SFH-012 (was: graceful_shutdown_failure)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SFH-012:
    name: graceful_shutdown_failure
    severity: S0
    blast: SYSTEM
    detect: no signal handlers, task.cancel() without await, no cleanup
    fix: signal handlers + await cancelled tasks + cleanup

  # --- DOMAIN-SPECIFIC (Atlas/Hive) ---

```

### DOM-006 (was: llm_cache_drops_tools)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-006:
    name: llm_cache_drops_tools
    severity: S1
    blast: SERVICE
    detect: LLM cache hit when tools param present (tool_calls lost)
    fix: skip cache when tools in kwargs

```

### DOM-008 (was: vector_dimension_mismatch)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-008:
    name: vector_dimension_mismatch
    severity: S0
    blast: DATA
    detect: embedding dimension != 1536 (DB uses 1536)
    fix: ensure model output matches DB vector dimension

```

### DOM-009 (was: thinking_model_empty_content)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-009:
    name: thinking_model_empty_content
    severity: S1
    blast: SERVICE
    detect: accessing msg.content from thinking models (gemini-3-pro) without fallback
    fix: use msg.content or getattr(msg, "reasoning_content", None) or ""

```

### DOM-010 (was: session_key_collision)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-010:
    name: session_key_collision
    severity: S1
    blast: ARCHITECTURE
    detect: two unrelated pipelines sharing same session/cache key
    fix: namespace session keys per pipeline

```

### DOM-012 (was: basehttpmiddleware_websocket)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-012:
    name: basehttpmiddleware_websocket
    severity: S0
    blast: SYSTEM
    detect: BaseHTTPMiddleware used (breaks WebSocket connections)
    fix: use raw ASGI middleware with scope["type"] check

  # --- ENTRIES ADDED 2026-03-21 (from first real review run) ---

```

### DOM-014 (was: global_pending_state)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-014:
    name: global_pending_state
    severity: S0
    blast: DATA
    detect: pending operations stored globally without scoping to session/user/thread
    fix: scope pending state by (session_id, user_id, topic_id) tuple
    discovered_by: codex (2026-03-21)

```

### DOM-016 (was: brain_type_split_domain_mismatch)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  DOM-016:
    name: brain_type_split_domain_mismatch
    severity: S1
    blast: SECURITY
    detect: domain derived from brain_type.split("_")[0] but some brain types don't follow this convention
    fix: explicit domain mapping dict, not string parsing
    discovered_by: codex (2026-03-21)

```

### CFG-004 (was: yaml_safe_load_no_env_expansion)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  CFG-004:
    name: yaml_safe_load_no_env_expansion
    severity: S0
    blast: DATA
    detect: config.yaml contains ${VAR} placeholder but yaml.safe_load() does not expand shell variables — stored as literal string
    fix: use envsubst pre-processing, or read DSNs from env vars directly instead of config.yaml
    discovered_by: env-var-audit (2026-03-25)

```

### CFG-006 (was: env_var_in_dotenv_but_not_in_docker_compose)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  CFG-006:
    name: env_var_in_dotenv_but_not_in_docker_compose
    severity: S0
    blast: SERVICE
    detect: env var defined in .env but NOT passed in docker-compose environment section — always empty inside container (MSADS_CLIENT_SECRET)
    fix: add to docker-compose.yml environment section
    discovered_by: env-var-audit (2026-03-25)

```

### CFG-007 (was: docker_compose_overrides_dotenv_silently)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  CFG-007:
    name: docker_compose_overrides_dotenv_silently
    severity: S1
    blast: CONFIG
    detect: same env var defined in both .env and docker-compose environment block with DIFFERENT values — compose wins silently (HCA_CURATION_MODEL)
    fix: single source of truth — either .env or compose, not both with different values
    discovered_by: env-var-audit (2026-03-25)

```

### LIM-001 (was: digest_truncation_loses_information)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  LIM-001:
    name: digest_truncation_loses_information
    severity: S1
    blast: DATA
    detect: digest or headline truncated with [:N] (N=500) — concentrated info silently cut
    fix: raise limit to 2000+ or remove, digests are the primary recall carrier
    discovered_by: limits-hunter (2026-03-25)

```

### LIM-002 (was: recall_max_tokens_override_restricts_context)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  LIM-002:
    name: recall_max_tokens_override_restricts_context
    severity: S1
    blast: DATA
    detect: recall() called with explicit max_tokens lower than default — caller artificially restricts KG context
    fix: remove max_tokens override, use function default
    discovered_by: limits-hunter (2026-03-25)
    instances_found: 4

```

### TEMPORAL-004 (was: scheduled_job_pile_up_no_max_instances)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  TEMPORAL-004:
    name: scheduled_job_pile_up_no_max_instances
    severity: S1
    blast: SERVICE
    detect: APScheduler add_job() without max_instances=1 — if job takes longer than interval, next invocation overlaps
    fix: add max_instances=1, misfire_grace_time=300 to every long-running job

```

### SEMANTIC-003 (was: concentration_overwrites_newer_with_older_data)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SEMANTIC-003:
    name: concentration_overwrites_newer_with_older_data
    severity: S1
    blast: DATA
    detect: Librarian UPDATE into existing artifact based on embedding similarity (distance), not recency — older artifact with high similarity absorbs newer data
    fix: compare data_as_of timestamps, reject concentration if target is older

```

### ORDERING-002 (was: startup_recovery_before_store_ready)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  ORDERING-002:
    name: startup_recovery_before_store_ready
    severity: S0
    blast: SYSTEM
    detect: HiveRunner.__init__ calls _recover_stale_missions before PG pool confirms connectivity — crashes on slow PG startup
    fix: retry loop with exponential backoff, or wrap recovery in try/except

```

### ORDERING-003 (was: specialist_session_persisted_before_brain_writes)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  ORDERING-003:
    name: specialist_session_persisted_before_brain_writes
    severity: S1
    blast: DATA
    detect: session_id saved to KG only on exit_code==0 but Brain KG writes happen INSIDE session — session_id loss on post-write failure causes duplicate actions on next run
    fix: check KG for actions tagged with session_id at session start to detect already-executed work

```

### SCALE-002 (was: vector_search_degradation_on_null_embeddings)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SCALE-002:
    name: vector_search_degradation_on_null_embeddings
    severity: S1
    blast: DATA
    detect: if GOOGLE_API_KEY fails for extended period, new artifacts accumulate with NULL embeddings — recall returns progressively fewer results, Brain operates blind
    fix: periodic check for NULL embedding percentage, CRISIS alert if > X%

```

### SCALE-003 (was: bm25_idf_per_instance_not_shared)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SCALE-003:
    name: bm25_idf_per_instance_not_shared
    severity: S1
    blast: DATA
    detect: PGStore._idf is per-instance — multiple store instances have independent IDF state, two agents get different BM25 rankings for same query
    fix: shared singleton IDF or compute at query time from single DB query

```

### GOVERNANCE-002 (was: approved_mission_not_priority_dispatched)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  GOVERNANCE-002:
    name: approved_mission_not_priority_dispatched
    severity: S1
    blast: SERVICE
    detect: after approval, mission enters "pending" but dispatch skips if all brain slots full — time-sensitive approval waits hours
    fix: reserve 1 brain slot for recently-approved missions (RESERVED_FOR_APPROVED pattern)

```

### EMBEDDING-001 (was: recall_query_uses_document_task_type)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  EMBEDDING-001:
    name: recall_query_uses_document_task_type
    severity: S2
    blast: DATA
    detect: recall_v2 calls embed() (RETRIEVAL_DOCUMENT) for query embedding instead of embed_for_query() (RETRIEVAL_QUERY) — reduces recall accuracy
    fix: audit every embed() call site, use embed_for_query() for search queries

```

### SIM-004 (was: connection_pool_exhaustion_concurrent_brains)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SIM-004:
    name: connection_pool_exhaustion_concurrent_brains
    severity: S1
    blast: SYSTEM
    detect: each Brain subprocess creates own PGStore with maxconn=N pool — 10 brains × N connections exceeds PG max_connections
    fix: reduce per-pool maxconn, or share pool across brains via unix socket
    discovered_by: opus-simulation (2026-03-25)

```

### SIM-007 (was: context_manager_protocol_missing)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SIM-007:
    name: context_manager_protocol_missing
    severity: S1
    blast: SERVICE
    detect: class used with `with X() as y:` but lacks __enter__/__exit__ — always raises AttributeError, masked by except fallback
    fix: add context manager protocol or remove with-statement usage
    discovered_by: opus-simulation (2026-03-25)

```

### SIM-008 (was: concentration_list_dedup_key_ordering)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SIM-008:
    name: concentration_list_dedup_key_ordering
    severity: S2
    blast: DATA
    detect: list deduplication uses json.dumps() as set key — dicts with same content but different key order treated as distinct, causing list growth
    fix: use json.dumps(x, sort_keys=True, default=str) for dedup keys
    discovered_by: opus-simulation (2026-03-25)

```

### SIM-010 (was: coo_response_goes_to_wrong_topic)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SIM-010:
    name: coo_response_goes_to_wrong_topic
    severity: S2
    blast: SERVICE
    detect: COO brain response always goes to founder_topic_id regardless of which topic the founder wrote in
    fix: track source topic in message context, reply to same topic
    discovered_by: opus-simulation (2026-03-25)

  # --- ENTRIES ADDED 2026-03-25 simulation round 2 (Opus 1M scenarios 7-12) ---

```

### SIM-017 (was: duplicate_attention_processing)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SIM-017:
    name: duplicate_attention_processing
    severity: S1
    blast: DATA
    detect: concurrent strategist sessions see the same attention queue items and create duplicate missions for the same issue — no claim/lock mechanism
    fix: atomic claim mechanism (set attention item to "claimed_by" session_id) or dedup missions by affected_entity
    discovered_by: opus-sim-round2 (2026-03-25)

```

### OPS-007 (was: recall_legacy_no_text_fallback)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  OPS-007:
    name: recall_legacy_no_text_fallback
    severity: S0
    blast: DATA
    detect: recall() (legacy, used by auto_recall) returns empty when vector_search fails — no text search fallback unlike recall_v2
    fix: add text search fallback to recall() matching recall_v2 pattern
    discovered_by: opus-sim-round7 (2026-03-25)

  # --- ENTRIES ADDED 2026-03-25 systematic sweep + contract verification ---

```

### SWEEP-003 (was: expression_double_execution)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SWEEP-003:
    name: expression_double_execution
    severity: S1
    blast: DATA
    detect: return expression calls a side-effecting function twice — e.g., `return fn(), check(fn())` executes fn() twice
    fix: assign to variable first, return variable
    discovered_by: sweep-domains (2026-03-25)

```

### SWEEP-007 (was: bfs_n_plus_1_query)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  SWEEP-007:
    name: bfs_n_plus_1_query
    severity: S1
    blast: SERVICE
    detect: graph traversal fetches each neighbor individually via store.get() — O(N) SQL queries instead of single batch
    fix: add batch_get(ids) method, use WHERE id = ANY(%s)
    discovered_by: sweep-kg (2026-03-25)

  # --- ENTRIES ADDED 2026-03-25 loop 5-6 (brainstorm angles + runtime) ---

```

### RUNTIME-003 (was: test_data_polluting_production_kg)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  RUNTIME-003:
    name: test_data_polluting_production_kg
    severity: S1
    blast: DATA
    detect: test/junk artifacts (Phase test, Test note, single-char headlines) accumulate in production KG, consuming Brain context and dispatch slots
    fix: deprecate junk, add headline validation in remember() to reject garbage
    discovered_by: runtime-audit (2026-03-25)

  # --- ENTRIES ADDED 2026-03-26 (Codex deep findings, missed by Claude review) ---

```

### CONC-001 (was: concentration_id_prefix_mismatch)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  CONC-001:
    name: concentration_id_prefix_mismatch
    severity: S0
    blast: DATA
    detect: LLM classifier returns truncated ID (8-char prefix) as conflict_id, but concentration logic calls store.get(truncated_id) expecting full UUID — UPDATE always fails, falls through to CREATE
    fix: resolve 8-char prefix back to full UUID by matching against the nearby items list (which has full IDs)
    discovered_by: codex (2026-03-26)

```

### RECALL-001 (was: bfs_noise_injection_auto_recall)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  RECALL-001:
    name: bfs_noise_injection_auto_recall
    severity: S1
    blast: DATA
    detect: auto_recall injects BFS-surfaced items with near-zero relevance score into Brain prompt — pollutes context with irrelevant artifacts
    fix: filter items with _score < 0.05 before injection into prompt
    discovered_by: codex (2026-03-26)

  # --- ENTRIES ADDED 2026-03-29 (unwired work, integration gaps) ---

```

### CANARY-001 (was: canary_legacy_path_not_faithful_to_pre_feature_code)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  CANARY-001:
    name: canary_legacy_path_not_faithful_to_pre_feature_code
    severity: S1
    blast: OBSERVABILITY
    detect: |
      A feature-flag rollout ships a canary monitor that compares new
      vs old behaviour on sampled inputs. The "old path" reconstruction
      in the monitor skips multipliers/gates the REAL old path applied
      (e.g. temporal decay, edge confidence, score>=X gate). The canary
      metric is systematically biased, producing false divergence
      alerts that look like the new path is regressing when both paths
      would actually agree if compared apples-to-apples.
    fix: |
      Apply the SAME pre-processing, multipliers, and post-gates in
      the canary's old-path reconstruction that the live old-path
      code applies. Best practice: call the real legacy function with
      a mode override rather than re-implementing a thin proxy, so
      the two can never drift. When exceptions occur in the legacy
      path, return None (not []) so the caller can distinguish "broken"
      from "empty" and skip rather than record as divergence.
    discovered_by: feature-dev-code-reviewer-sonnet-2026-04-19 +
      silent-failure-hunter-sonnet-2026-04-19 + codex-gpt5.4-2026-04-19
      (triple-convergent)

```

### METRIC-001 (was: jaccard_on_small_set_discards_order_and_has_few_discrete_values)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  METRIC-001:
    name: jaccard_on_small_set_discards_order_and_has_few_discrete_values
    severity: S2
    blast: OBSERVABILITY
    detect: |
      A quality metric uses set Jaccard (|A∩B|/|A∪B|) on top-K results
      where K is small (e.g. 5). Two problems: (a) set comparison
      discards rank order — a full reorder of the same K items scores
      1.0; (b) at K=5 there are only 6 discrete Jaccard values
      (0, 0.111, 0.25, 0.429, 0.667, 1.0). A threshold like 0.3 sits
      between two discrete values; at small n, statistical noise
      dominates.
    fix: |
      For rank-sensitive metrics, use rank-biased overlap (RBO) or a
      position-weighted overlap. For the coarse-value problem,
      accumulate raw overlap counts (integer 0-K) instead of averaging
      ratios; or widen K to 20 where the number of discrete values
      scales with K(K+1)/2.
    discovered_by: codex-gpt5.4-2026-04-19

  # --- META-PATTERN ADDED 2026-04-19 (4-cycle synthesis: N.4, N.5 core, N.5 canary, N.6) ---

```

### META-003 (was: self_review_blind_to_behavior_addition_beyond_packet)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  META-003:
    name: self_review_blind_to_behavior_addition_beyond_packet
    severity: S2
    blast: ARCHITECTURE
    detect: |
      When codex implements from a packet, it sometimes adds beneficial-looking
      behavior beyond spec (e.g. "also raise on body status != ok in compute_client").
      These additions pass the reviewer's own self-review because they're coherent
      and improve UX for happy-path callers — but they silently change the documented
      API contract. Downstream callers who wrote to the old contract break.
    fix: |
      Opus spot-check (step 6 of leader cycle) must diff the delivered symbols'
      signatures/contracts against the packet's stated shape. Any shape divergence
      — even beneficial — is flagged and either rolled back or explicitly accepted
      in the commit message.
    discovered_by: opus spot-check 2026-04-20

  # --- ENTRIES ADDED 2026-04-20 (Hive compute async queue, 2-round fix loop) ---

```

### QUEUE-005 (was: sqlite_cas_timestamp_equality_drop)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  QUEUE-005:
    name: sqlite_cas_timestamp_equality_drop
    severity: S1
    blast: SERVICE
    detect: |
      SQLite CAS UPDATE includes timestamp equality in WHERE — ISO format variance between
      SELECT and UPDATE causes silent 0-row claims even though SELECT returned candidates.
    fix: |
      Drop timestamp equality from CAS. Use (queue_item_id, attempts) as canonical guard.
    discovered_by: PKT-1 logic-reviewer 2026-04-19

```

### HASH-001 (was: hashtext_32bit_collision)
Reason: instance-specific, project-specific, or too narrative for active reviewer taxonomy after cleanup.

Original entry:
```yaml
  HASH-001:
    name: hashtext_32bit_collision
    severity: S2
    blast: DATA
    detect: |
      PostgreSQL `hashtext(...)` used as advisory lock key or unique index
      derivation with more than a few hundred distinct string inputs.
      `hashtext` returns a 32-bit int; collision probability crosses
      0.1% around ~3000 inputs.
    fix: |
      Use `hashtextextended(text, 0)` (PG 11+) for a 64-bit key. Document
      the birthday-paradox collision rate at your expected scale.
    discovered_by: gemini-3-pro-2026-04-18

```
