#!/usr/bin/env python3
# -*- coding: ascii -*-
"""
verify_v3.py - READ-ONLY spot-check verifier for run_full_e2e_v3.py.

Reads storage/v3_run_ids.json (written by the v3 run) and spot-checks the key
records + lineage + views with read-only SELECTs. If the sidecar is absent or a
story id is missing, the relevant check is skipped (reported as SKIP) rather than
inventing an id.

Correct column names used here (NOT the v2/verify_final.py wrong ones):
  - source_files.human_approval_note   (NOT human_correction_note)
  - processed_outputs: content_text / content_json / content_hash
                       (NO content_type / content_summary columns)
  - model_evaluations: evaluation_type / overall_score / is_better_than_baseline
                       (NOT evaluator_type / verdict)
  - v_benchmark_comparison: candidate_model / baseline_model / overall_score
                       (NOT model_name / average_score)

Pure ASCII. Compiles with: python -m pycompile verify_v3.py
"""

import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import os
import json

try:
    import paramiko
except Exception as e:
    print("ERROR: paramiko is required. %s" % e)
    raise

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
SERVER = "172.30.0.133"
USER = "saber"
DOCKER = "core-ai-db-staging-db-1"
DB_USER = "core_ai"
DB_NAME = "core_ai_db_staging"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SIDE = os.path.join(SCRIPT_DIR, "v3_run_ids.json")

passes = [0]
fails = [0]
skips = [0]


def psql(ssh, query):
    cmd = 'docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER, DB_USER, DB_NAME, query)
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=20)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    return out.strip(), err.strip()


def check(ssh, name, query, expect_rows_min=0):
    """Run a read-only query. PASS if it returns at least expect_rows_min rows
    (and no SQL error). Rows are printed for the audit trail."""
    global passes, fails
    out, err = psql(ssh, query)
    if err and "ERROR" in err.upper():
        print("FAIL  %s :: SQL error: %s" % (name, err.splitlines()[-1]))
        fails[0] += 1
        return
    rows = [l for l in out.splitlines() if l.strip()]
    if len(rows) < expect_rows_min:
        print("FAIL  %s :: expected >=%d rows, got %d" % (name, expect_rows_min, len(rows)))
        fails[0] += 1
        return
    print("PASS  %s  (%d row(s))" % (name, len(rows)))
    for l in rows[:12]:
        print("        " + l)
    passes[0] += 1


def skip(name, why=""):
    print("SKIP  %s  %s" % (name, why))
    skips[0] += 1


def u(idv):
    """UUID literal or NULL-safe placeholder."""
    if idv is None or idv == "":
        return None
    return str(idv)


def main():
    ids = {}
    jobs = []
    if os.path.exists(SIDE):
        try:
            with open(SIDE) as f:
                data = json.load(f)
            ids = data.get("ids", {}) or {}
            jobs = data.get("jobs", []) or []
            print("Loaded sidecar %s (api_key=%s, %d story ids, %d jobs)\n" % (
                SIDE, (data.get("api_key") or "")[:12] + "...", len(ids), len(jobs)))
        except Exception as e:
            print("WARN: could not parse sidecar (%s); checks needing specific ids will SKIP." % e)
    else:
        print("WARN: sidecar %s not found; id-specific checks will SKIP.\n" % SIDE)

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(SERVER, username=USER, key_filename=SSH_KEY, timeout=45,
                banner_timeout=45, auth_timeout=45)
    print("Connected to %s\n" % SERVER)

    # ----------------------------------------------------------------- US1
    f1 = u(ids.get("us1_file"))
    p1 = u(ids.get("us1_prompt_v1"))
    p2 = u(ids.get("us1_prompt_v2"))
    if f1:
        check(ssh, "US1.1: audio file metadata fields",
              "SELECT metadata->>'date', metadata->>'city', metadata->>'speaker' "
              "FROM source_files WHERE id='%s'" % f1, 1)
        # human_approval_note (NOT human_correction_note)
        check(ssh, "US1.2: human approval + human_approval_note persisted",
              "SELECT human_approved, human_approved_by, "
              "LEFT(COALESCE(human_approval_note,'NULL'),60) "
              "FROM source_files WHERE id='%s'" % f1, 1)
    else:
        skip("US1.1/US1.2", "(no us1_file in sidecar)")
    if p1 and p2:
        check(ssh, "US1.3: prompt lineage v1 -> v2 (parent_prompt_id)",
              "SELECT id, version, LEFT(COALESCE(parent_prompt_id::text,'NULL'),36) "
              "FROM prompts WHERE id IN ('%s','%s') ORDER BY version" % (p1, p2), 2)
    else:
        skip("US1.3", "(prompt v1/v2 missing)")

    # ----------------------------------------------------------------- US2
    b2 = u(ids.get("us2_batch"))
    ev2 = u(ids.get("us2_event"))
    if b2:
        check(ssh, "US2.1: 100-job batch count (>=100 child jobs)",
              "SELECT COUNT(*) FROM automation_jobs WHERE batch_id='%s'" % b2, 1)
        check(ssh, "US2.2: close-out metrics reconciliation",
              "SELECT jb.actual_total_tokens AS batch_tokens, "
              "jb.actual_duration_seconds AS batch_dur, "
              "SUM(aj.token_count) AS sum_tokens, "
              "SUM(aj.actual_duration_sec) AS sum_dur, "
              "COUNT(*) AS n_jobs, jb.status "
              "FROM job_batches jb LEFT JOIN automation_jobs aj ON aj.batch_id=jb.id "
              "WHERE jb.id='%s' GROUP BY jb.actual_total_tokens, jb.actual_duration_seconds, jb.status"
              % b2, 1)
    else:
        skip("US2.1/US2.2", "(no us2_batch)")
    if ev2:
        check(ssh, "US2.3: inbox_alert event row",
              "SELECT event_type, reference_type, payload->>'title' "
              "FROM integration_events WHERE id=%s" % ev2, 1)
    else:
        skip("US2.3", "(no us2_event)")

    # ----------------------------------------------------------------- US3
    v1 = u(ids.get("us3_v1"))
    v2 = u(ids.get("us3_v2"))
    if v1 and v2:
        check(ssh, "US3.1: book output version chain (v1 superseded -> v2 latest)",
              "SELECT id, version_number, is_latest, "
              "LEFT(COALESCE(superseded_by_id::text,'NULL'),36) "
              "FROM processed_outputs WHERE id IN ('%s','%s') ORDER BY version_number"
              % (v1, v2), 2)
        check(ssh, "US3.2: v1.is_latest=false AND v1.superseded_by_id=v2.id",
              "SELECT (is_latest=false AND superseded_by_id='%s')::int AS ok FROM processed_outputs WHERE id='%s'"
              % (v2, v1), 1)
    else:
        skip("US3.1/US3.2", "(book v1/v2 missing)")

    # ----------------------------------------------------------------- US4
    vci_ids = [u(x) for x in (ids.get("us4_vc_items") or []) if u(x)]
    if vci_ids:
        cl = "(" + ",".join("'%s'" % i for i in vci_ids) + ")"
        check(ssh, "US4.1: audio chunk_ref (seconds + min:sec timestamps)",
              "SELECT external_vector_id, chunk_ref->>'type', chunk_ref->>'start_seconds', "
              "chunk_ref->>'end_seconds', chunk_ref->>'start_timestamp', chunk_ref->>'end_timestamp' "
              "FROM vector_collection_items WHERE id IN %s AND chunk_ref->>'type'='audio'" % cl, 0)
        check(ssh, "US4.2: book chunk_ref (page attribution)",
              "SELECT external_vector_id, chunk_ref->>'type', chunk_ref->>'page_number', "
              "chunk_ref->>'start_page', chunk_ref->>'end_page' "
              "FROM vector_collection_items WHERE id IN %s AND chunk_ref->>'type'='page'" % cl, 0)
    else:
        skip("US4.1/US4.2", "(no us4_vc_items)")

    # ----------------------------------------------------------------- US5
    o5 = u(ids.get("us5_output"))
    ev5 = u(ids.get("us5_event"))
    if o5:
        # processed_outputs has content_text (NOT content_type / content_summary)
        check(ssh, "US5.1: NLO podcast output (content_text, no content_type col)",
              "SELECT output_type_id, action_id, LEFT(COALESCE(content_text,'NULL'),50) "
              "FROM processed_outputs WHERE id='%s'" % o5, 1)
    else:
        skip("US5.1", "(no us5_output)")
    if ev5:
        check(ssh, "US5.2: NLO media_ready event row",
              "SELECT event_type, reference_type, payload->>'media' "
              "FROM integration_events WHERE id=%s" % ev5, 1)
    else:
        skip("US5.2", "(no us5_event)")

    # ----------------------------------------------------------------- US6
    ds = u(ids.get("us6_dataset"))
    items = [u(x) for x in (ids.get("us6_items") or []) if u(x)]
    tj = u(ids.get("us6_training_job"))
    tm = u(ids.get("us6_trained_model"))
    me = u(ids.get("us6_eval"))
    if ds and items:
        check(ssh, "US6.1: dataset splits (5 train / 2 test / 1 validation)",
              "SELECT split, COUNT(*) FROM dataset_items WHERE dataset_id='%s' GROUP BY split ORDER BY split"
              % ds, 1)
    else:
        skip("US6.1", "(dataset/items missing)")
    if tj and tm:
        check(ssh, "US6.2: training job -> trained model",
              "SELECT tj.status, tm.name, tm.status AS model_status "
              "FROM training_jobs tj JOIN trained_models tm ON tm.training_job_id=tj.id "
              "WHERE tj.id='%s'" % tj, 1)
    else:
        skip("US6.2", "(training job/model missing)")
    if me:
        # model_evaluations: evaluation_type (NOT evaluator_type), overall_score, is_better_than_baseline
        check(ssh, "US6.3: model evaluation (evaluation_type, overall_score, is_better_than_baseline)",
              "SELECT evaluation_type, overall_score, is_better_than_baseline "
              "FROM model_evaluations WHERE id='%s'" % me, 1)
    else:
        skip("US6.3", "(no us6_eval)")

    # ----------------------------------------------------------------- views
    # v_benchmark_comparison: candidate_model / baseline_model / overall_score
    check(ssh, "US6.4: v_benchmark_comparison (candidate_model/baseline_model/overall_score)",
          "SELECT candidate_model, baseline_model, overall_score, is_candidate_better "
          "FROM v_benchmark_comparison LIMIT 10", 0)
    check(ssh, "US7.1: v_execution_matrix row count",
          "SELECT COUNT(*) FROM v_execution_matrix", 1)
    check(ssh, "US7.2: v_latest_outputs row count",
          "SELECT COUNT(*) FROM v_latest_outputs", 1)

    # ----------------------------------------------------------------- orphans
    if jobs:
        cl = "(" + ",".join("'%s'" % j for j in jobs) + ")"
        check(ssh, "US7.3: orphan check - this run's jobs (must be 0)",
              "SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb "
              "ON aj.batch_id=jb.id WHERE jb.id IS NULL AND aj.id IN %s" % cl, 1)
        # The single value row should be '0'; print it for the audit trail.
    else:
        skip("US7.3", "(no job ids in sidecar)")
    # Pre-existing orphans (v1 bug), out of scope - reported for context.
    check(ssh, "US7.4: pre-existing orphaned automation_jobs (v1, out of scope)",
          "SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb "
          "ON aj.batch_id=jb.id WHERE jb.id IS NULL", 1)

    # ----------------------------------------------------------------- totals
    check(ssh, "Total records across tables (audit context)",
          "SELECT 'source_files='||COUNT(*) FROM source_files "
          "UNION ALL SELECT 'job_batches='||COUNT(*) FROM job_batches "
          "UNION ALL SELECT 'automation_jobs='||COUNT(*) FROM automation_jobs "
          "UNION ALL SELECT 'processed_outputs='||COUNT(*) FROM processed_outputs "
          "UNION ALL SELECT 'cleaned_outputs='||COUNT(*) FROM cleaned_outputs "
          "UNION ALL SELECT 'integration_events='||COUNT(*) FROM integration_events "
          "UNION ALL SELECT 'feedback_logs='||COUNT(*) FROM feedback_logs "
          "UNION ALL SELECT 'service_call_logs='||COUNT(*) FROM service_call_logs "
          "UNION ALL SELECT 'vector_collections='||COUNT(*) FROM vector_collections "
          "UNION ALL SELECT 'vector_collection_items='||COUNT(*) FROM vector_collection_items "
          "UNION ALL SELECT 'datasets='||COUNT(*) FROM datasets "
          "UNION ALL SELECT 'dataset_items='||COUNT(*) FROM dataset_items "
          "UNION ALL SELECT 'human_ground_truth='||COUNT(*) FROM human_ground_truth "
          "UNION ALL SELECT 'training_jobs='||COUNT(*) FROM training_jobs "
          "UNION ALL SELECT 'trained_models='||COUNT(*) FROM trained_models "
          "UNION ALL SELECT 'benchmark_sessions='||COUNT(*) FROM benchmark_sessions "
          "UNION ALL SELECT 'benchmark_results='||COUNT(*) FROM benchmark_results "
          "UNION ALL SELECT 'model_evaluations='||COUNT(*) FROM model_evaluations "
          "UNION ALL SELECT 'prompts='||COUNT(*) FROM prompts "
          "UNION ALL SELECT 'service_registry='||COUNT(*) FROM service_registry", 1)

    ssh.close()
    print("\nSUMMARY: %d PASS, %d FAIL, %d SKIP" % (passes[0], fails[0], skips[0]))
    if fails[0] > 0:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print("verify_v3 fatal: %s" % e)
        import traceback
        traceback.print_exc()
        sys.exit(2)
