#!/usr/bin/env python3
# -*- coding: ascii -*-
# Cleanup the live E2E v3 records left by the E2E_NO_CLEANUP run.
# Child-first, cascade-safe: jobs BEFORE batches. Uses the sidecar ids, with
# robust sweeps for anything not in the sidecar (vc_book, scl, feedbacks,
# clean_prompt, us3_batch, base anchor prompts, temp api key).
import sys
sys.stdout.reconfigure(encoding="utf-8")
import os, json, paramiko

SSH_KEY = "C:/Users/s.tabatabaei/.ssh/id_ed25519"
SERVER = "172.30.0.133"
DOCKER_DB = "core-ai-db-staging-db-1"
DB_USER = "core_ai"; DB_NAME = "core_ai_db_staging"
HERE = os.path.dirname(os.path.abspath(__file__))
SIDE = os.path.join(HERE, "v3_run_ids.json")

ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(SERVER, username="saber", key_filename=SSH_KEY, timeout=45)

def psql(q, t=180):
    _, o, e = ssh.exec_command('docker exec %s psql -U %s -d %s -Atc "%s"' % (DOCKER_DB, DB_USER, DB_NAME, q), timeout=t)
    return o.read().decode(errors="replace").strip(), e.read().decode(errors="replace").strip()

data = json.load(open(SIDE))
ids = data.get("ids", {})
jobs = data.get("jobs", [])

def ids_list(*keys):
    out = []
    for k in keys:
        v = ids.get(k)
        if isinstance(v, list):
            out.extend([x for x in v if x])
        elif v:
            out.append(v)
    return out

def dlist(table, rows):
    clean = [r for r in rows if r]
    if not clean:
        print("  %-26s none" % table); return
    cl = "(" + ",".join("'%s'" % i for i in clean) + ")"
    out, err = psql("DELETE FROM %s WHERE id IN %s" % (table, cl))
    print("  %-26s %d rows  err=%s" % (table, len(clean), err or "-"))

print("Cleaning child-first (jobs BEFORE batches)...")
dlist("model_evaluations", [ids.get("us6_eval")])
dlist("benchmark_results", ids.get("us6_bench_results") or [])
dlist("benchmark_sessions", [ids.get("us6_bench_session")])
dlist("trained_models", [ids.get("us6_trained_model")])
dlist("training_jobs", [ids.get("us6_training_job")])
dlist("dataset_items", ids.get("us6_items") or [])
dlist("datasets", [ids.get("us6_dataset")])
dlist("human_ground_truth", [ids.get("us6_gt")])
dlist("vector_collection_items", ids.get("us4_vc_items") or [])
# vector_collections: us4_vc_audio is in sidecar; us4_vc_book is NOT - sweep the
# audio+book collections created this run by name pattern.
vc_audio = ids.get("us4_vc_audio")
out, err = psql("DELETE FROM vector_collections WHERE name IN ('US4 Audio Collection','US4 Book Collection') OR id='%s'" % (vc_audio or "00000000-0000-0000-0000-000000000000"))
print("  %-26s swept by name  err=%s" % ("vector_collections", err or "-"))
dlist("cleaned_outputs", [ids.get("us3_cleaned")])
outs = [ids.get("us1_output"), ids.get("us3_v1"), ids.get("us3_v2"), ids.get("us5_output")]
dlist("processed_outputs", [i for i in outs if i])
dlist("integration_events", [i for i in [ids.get("us2_event"), ids.get("us5_event")] if i])
# service_call_logs + feedback_logs: ids NOT in sidecar; sweep the rows created
# this run. They are bigint serial; the 2 latest scl + 3 latest fb are ours.
out, err = psql("DELETE FROM service_call_logs WHERE id IN (SELECT id FROM service_call_logs ORDER BY id DESC LIMIT 2)")
print("  %-26s swept latest 2  err=%s" % ("service_call_logs", err or "-"))
out, err = psql("DELETE FROM feedback_logs WHERE id IN (SELECT id FROM feedback_logs ORDER BY id DESC LIMIT 3)")
print("  %-26s swept latest 3  err=%s" % ("feedback_logs", err or "-"))
# prompts: sidecar v1/v2 + sweep all e2e-tagged prompts (base anchor + clean +
# learned) by tag.
out, err = psql("DELETE FROM prompts WHERE id IN ('%s','%s') OR tags::text LIKE '%%e2e%%'" % (
    ids.get("us1_prompt_v1") or "00000000-0000-0000-0000-000000000000",
    ids.get("us1_prompt_v2") or "00000000-0000-0000-0000-000000000000"))
print("  %-26s swept (v1/v2 + e2e-tagged)  err=%s" % ("prompts", err or "-"))
# CRITICAL: jobs BEFORE batches
dlist("automation_jobs", jobs)
batches = ids_list("us1_batch", "us2_batch", "us3_batch", "us5_batch")
dlist("job_batches", batches)
files = ids_list("us1_file", "us3_book", "us3_scanned")
dlist("source_files", files)
# temp api key: not in sidecar; sweep e2e-v3 temp keys by name pattern.
out, err = psql("DELETE FROM api_keys WHERE name LIKE 'e2e-v3-%' OR name LIKE 'e2e_v3_%'")
print("  %-26s swept e2e-v3 temp key  err=%s" % ("api_keys", err or "-"))

# post-cleanup orphan check for this run's jobs
cl = "(" + ",".join("'%s'" % j for j in jobs if j) + ")"
out, err = psql("SELECT COUNT(*) FROM automation_jobs aj LEFT JOIN job_batches jb ON aj.batch_id=jb.id WHERE jb.id IS NULL AND aj.id IN %s" % cl)
print("POST-CLEANUP orphan check (this run's jobs):", out, err or "")
ssh.close()
print("CLEANUP_DONE")
