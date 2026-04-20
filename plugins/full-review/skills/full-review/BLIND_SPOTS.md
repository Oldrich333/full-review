# BLIND_SPOTS.md — what each LLM family tends to miss

Empirically observed across real review sessions. Each family's blind spots
explain WHY cross-family review (R2) finds residual bugs that R1 (same family)
missed.

Append-only log. Do not edit prior entries — they are historical evidence.

```yaml
claude_sonnet_family:
  strengths:
    - single_file_code_flow
    - small_file_set_cross_file
    - unwired_symbol_detection (grep-new-function-for-callers pattern)
    - test_mock_fidelity_vs_prod_api
    - log_level_calibration_debug_vs_warning
    - observability_dark_monitor_blind_pattern
    - runtime_import_trace_empirical_verification
    - bare_except_pass_silent_failure_pattern
  known_misses:
    - multi_conn_race_window_commit_a_then_b_then_c
    - timing_analysis_across_retry_chains
    - security_threat_model_on_prompt_inputs
    - composite_key_collision_via_delimiter
    - unbounded_vs_bounded_score_linear_combo
    - rolling_deploy_constant_key_split_brain
    - live_external_verification (accepts API constants at face value without checking SDK docs)
    - prompt_vs_code_enforcement_divergence (reads both but does not cross-compare)
    - callee_signature_verification (speculates about raising vs returning)
    - taxonomy_reachability (branch exists ≠ branch is reachable by error it catches)

codex_gpt5_family:
  strengths:
    - multi_file_multi_conn_control_flow_trace
    - systematic_edge_case_enumeration
    - rollback_cascade_completeness
    - retry_checkpoint_resume_state_correctness
    - worst_case_hold_duration_math
    - prompt_injection_threat_model
    - composite_key_collision_via_delimiter
    - batch_migration_processed_ids_semantics
    - temporal_window_vs_state_flag_semantic
    - SDK_docs_cross_check
  known_misses:
    - test_mock_fidelity_vs_prod_api
    - unwired_symbol_detection (often missed; Sonnet catches)
    - log_level_granularity_fine_tuning
    - python_specific_concurrency (FastAPI thread-pool race, GIL interplay, asyncio backpressure)
    - preexec_fn_fork_safety (logging mutex deadlock inherited by child)
    - runtime_probing_of_data_transformation_paths (tag canonicalization, embedding, digest)
    - enumeration_breadth_on_silent_failure_subtypes (tends to cluster; Sonnet enumerates 13+)
    - attack_surface_cataloging_on_trust_boundary_changes (notes risk; Sonnet lists 3+ concrete vectors)

gemini_3_family:
  strengths:
    - numeric_bounds_and_distribution_math
    - race_condition_phrasing
    - measurement_semantics_divergence_vs_precision
    - hash_collision_analysis_bit_width
    - unbounded_vs_bounded_score_linear_combo
  known_misses:
    - empirical_verification_runtime_import
    - test_mock_fidelity
  availability:
    flash: usually_available (separate quota)
    pro: periodically rate_limited (MODEL_CAPACITY_EXHAUSTED 30-60% of cycles)

self_review_blind_spots:
  # When the SAME family both writes and reviews its own code, these classes slip through.
  # Observed most strongly on Codex self-review (workflow: Codex writes packet, Codex self-reviews).
  misses:
    - integration_gaps_with_unbuilt_downstream_consumers
    - silent_observability_holes (metric never computed because caller fires-and-forgets)
    - default_values_that_look_reasonable_but_drift_semantics
    - implicit_coupling_via_shared_metadata_keys_without_schema
    - test_alignment_with_own_buggy_implementation (happy-path coverage, adversarial absent)
    - dependency_semantic_choices_that_look_local_but_affect_whole_pipeline
  mitigation: R2 cross-family review after R1 self-review

ALL_FAMILIES_shared_blind_spot:
  name: UNWIRED WORK
  why: |
    All diff-based reviewers check WHAT CHANGED. None check WHAT SHOULD HAVE
    CHANGED BUT DIDN'T. When an agent writes a new function, all reviewers check
    correctness. None check whether the function is actually called from the
    pipeline. When a base module is redesigned, reviewers check the new design;
    none check whether downstream consumers were updated to use it.
    Result: cosmetic changes that look perfect in review but have zero runtime effect.
  mitigation: |
    Explicit UNWIRED check in prompt — for each new function/class, grep for
    callers across the ENTIRE codebase. Zero callers outside definition + tests = S0.

cross_family_convergence_rules:
  "3+_families_agree": ~100% true-positive — fix immediately
  "2_families_agree":  ~95% true-positive — fix unless clear duplicate
  "1_family_unique":   ~80% true-positive — verify, then fix
  use: prioritize fix queue by family-count first, severity second

pairing_principle: |
  Never run only one family for critical reviews. Diversity is the signal.
  The sessions where Codex alone flagged "authorization tiers prompt-only,
  not code-enforced" (load-bearing S1) and where Sonnet alone flagged runtime
  tag-drop data corruption were the highest-value unique outputs observed.
```
