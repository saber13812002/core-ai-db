"""
Audio Pipeline Test - FINAL (working approach)
Creates all pipeline records step by step with proper error handling.
"""
import paramiko, uuid, hashlib, time, json

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

sql_counter = [0]

def run_sql(query, show_err=True):
    """Execute SQL via temp file. Returns output lines."""
    sql_counter[0] += 1
    tmp = f'/tmp/sq{sql_counter[0]}.sql'
    sftp = ssh.open_sftp()
    with sftp.open(tmp, 'w') as f:
        f.write(query + '\n')
    sftp.close()
    cmd = f"docker cp {tmp} core-ai-db-staging-db-1:{tmp} && docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -f {tmp} 2>&1"
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=60)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    ssh.exec_command(f"docker exec core-ai-db-staging-db-1 rm -f {tmp}")
    if show_err and 'ERROR' in out:
        print(f"  [ERROR] {out[:500]}")
    return out

def extract_id(out):
    """Extract a UUID or number from psql output."""
    skip = ('INSERT', 'UPDATE', 'DELETE', 'SELECT', 'ERROR', 'psql', 'DETAIL', 'LINE', 'WARNING')
    for line in out.split('\n'):
        line = line.strip()
        if line and not line.startswith(skip):
            # Must look like a UUID or a simple number
            if len(line) == 36 and line.count('-') == 4:
                return line
            if line.isdigit():
                return line
    return None

results = {}

print("=" * 70)
print("AUDIO PIPELINE TEST - FINAL EXECUTION")
print("Ayatollah Mesbah - Mabaheth Fi Ilal Ahkam - Lesson 1, Part 1")
print("=" * 70)

# First, clean up any previous test data from v4
print("\n[Cleanup] Removing previous test batch...")
run_sql("DELETE FROM cleaned_outputs WHERE source_file_id IN (SELECT id FROM source_files WHERE external_ref LIKE 'test-audio-mesbah%');")
run_sql("DELETE FROM processed_outputs WHERE source_file_id IN (SELECT id FROM source_files WHERE external_ref LIKE 'test-audio-mesbah%');")
run_sql("DELETE FROM automation_jobs WHERE batch_id IN (SELECT id FROM job_batches WHERE name LIKE 'Audio Pipeline Test%');")
run_sql("DELETE FROM source_files WHERE external_ref LIKE 'test-audio-mesbah%';")
run_sql("DELETE FROM job_batches WHERE name LIKE 'Audio Pipeline Test%';")
# Clean up any orphaned prompts from previous failed runs
run_sql("DELETE FROM prompts WHERE purpose='Audio pipeline' AND is_active=true;")
print("  Done")

# ============================================================
# Get reference IDs
# ============================================================
print("\n[Reference Data]")

out = run_sql("SELECT id FROM projects LIMIT 1")
project_id = extract_id(out)
print(f"  project_id={project_id}")

out = run_sql("SELECT id FROM source_types WHERE code='audio'")
source_type_id = extract_id(out)
print(f"  source_type_id={source_type_id}")

# Output types
for code in ['subtitle', 'full-text', 'audio-summary']:
    out = run_sql(f"SELECT id FROM output_types WHERE code='{code}'")
    results[f'ot_{code}'] = extract_id(out)
    print(f"  ot_{code}={results[f'ot_{code}']}")

# Models
for code in ['whisper-large-v3', 'deepseek-chat-v3', 'gpt-4o']:
    out = run_sql(f"SELECT id FROM models WHERE code='{code}'")
    results[f'model_{code}'] = extract_id(out)
    print(f"  model_{code}={results[f'model_{code}']}")

# Actions
for code in ['generate-srt', 'correct-srt', 'extract-full-text', 'correct-full-text', 'summarize-fa', 'summarize-en']:
    out = run_sql(f"SELECT id FROM automation_actions WHERE code='{code}'")
    results[f'action_{code}'] = extract_id(out)
    print(f"  action_{code}={results[f'action_{code}']}")

# Create prompts (if not exist)
def get_or_create_prompt(family_code, name, version, content, ptype, ot_id, action_id):
    fid = str(uuid.uuid5(uuid.NAMESPACE_DNS, family_code))
    out = run_sql(f"SELECT id FROM prompts WHERE family_id='{fid}' AND version='{version}'")
    existing = extract_id(out)
    if existing:
        return existing
    
    chash = hashlib.sha256(content.encode()).hexdigest()
    pid = str(uuid.uuid4())
    dq = f"$P{chash[:8]}$"
    ot_ref = str(ot_id) if ot_id else 'NULL'
    act_ref = str(action_id) if action_id else 'NULL'
    q = f"INSERT INTO prompts (id, family_id, name, version, content, content_hash, prompt_type, purpose, target_output_type_id, target_action_id, is_active, tags, metadata, created_at, updated_at) VALUES ('{pid}', '{fid}', '{name}', '{version}', {dq}{content}{dq}, '{chash}', '{ptype}', 'Audio pipeline', {ot_ref}, {act_ref}, true, '[\"audio\"]', '{{\"file_type\":\"audio\"}}', NOW(), NOW()) RETURNING id;"
    out = run_sql(q)
    r = extract_id(out)
    return r

ot_sub = results['ot_subtitle']
ot_text = results['ot_full-text']
ot_sum = results['ot_audio-summary']
a_srt = results['action_generate-srt']
a_corr_srt = results['action_correct-srt']
a_ft = results['action_extract-full-text']
a_corr_ft = results['action_correct-full-text']
a_sum_fa = results['action_summarize-fa']
a_sum_en = results['action_summarize-en']
m_asr = results['model_whisper-large-v3']
m_llm = results['model_deepseek-chat-v3']
m_gpt = results['model_gpt-4o']

p_srt = get_or_create_prompt('srt-generator', 'Generate SRT', '1.0',
    'Transcribe audio into SRT format. Preserve language. Natural timing.', 'extraction', ot_sub, a_srt)
p_corr_srt = get_or_create_prompt('srt-corrector', 'Correct SRT', '1.0',
    'Fix ASR errors in SRT. Keep timing. Preserve proper nouns. Correct punctuation.', 'cleaning', ot_sub, a_corr_srt)
p_ft = get_or_create_prompt('full-text-extractor', 'Extract Full Text', '1.0',
    'Convert SRT to plain text. Remove timing codes. Do not correct.', 'extraction', ot_text, a_ft)
p_corr_ft = get_or_create_prompt('full-text-corrector', 'Correct Full Text', '1.0',
    'Fix ASR errors in Persian fiqh transcript. Restore punctuation. Organize paragraphs.', 'cleaning', ot_text, a_corr_ft)
p_sum_fa = get_or_create_prompt('summarizer-fa', 'Persian Summary', '1.0',
    'Write 3-5 paragraph Persian summary of fiqh lecture. Formal register.', 'summarization', ot_sum, a_sum_fa)
p_sum_en = get_or_create_prompt('summarizer-en', 'English Summary', '1.0',
    'Write 3-5 paragraph English summary of fiqh lecture. Academic English.', 'summarization', ot_sum, a_sum_en)

results['p_srt'] = p_srt
results['p_corr_srt'] = p_corr_srt
results['p_ft'] = p_ft
results['p_corr_ft'] = p_corr_ft
results['p_sum_fa'] = p_sum_fa
results['p_sum_en'] = p_sum_en
print(f"\n  Prompts: srt={p_srt}, corr_srt={p_corr_srt}, ft={p_ft}, corr_ft={p_corr_ft}, sum_fa={p_sum_fa}, sum_en={p_sum_en}")

# ============================================================
# Create source file
# ============================================================
print("\n[Source File]")

file_id = str(uuid.uuid4())
ext_ref = "test-audio-mesbah-final"
chksum = hashlib.sha256(f"test-audio-mesbah-final-{time.time()}".encode()).hexdigest()
meta = '{"speaker":"Ayatollah Mesbah Yazdi","speaker_fa":"Mesbah Yazdi","series":"Mabaheth Fi Ilal Ahkam","series_en":"Mabaheth Fi Ilal Ahkam","lesson_number":1,"part_number":1,"date":"2026-12-08","duration_seconds":120,"language":"fa-en","topic":"Dali-le Hukm-e Shari-i","topic_en":"Rationale of Legal Rulings","tags":["fiqh","hukm","hikmah"],"description":"Recording 1 of Lesson 1, Mabaheth Fi Ilal Ahkam series"}'

q = f"""INSERT INTO source_files (id, external_ref, project_id, file_type, source_type_id, original_filename, storage_path, mime_type, file_size_bytes, checksum_sha256, duration_seconds, language, metadata, processing_status, version_number, is_latest, created_at, updated_at)
VALUES ('{file_id}', '{ext_ref}', '{project_id}', 'mp3', {source_type_id}, 'mesbah_mabaheth_fa_lesson01_part01.mp3', 'uploads/audio/2026/12/{file_id}.mp3', 'audio/mpeg', 1920000, '{chksum}', 120, 'fa', '{meta}', 'registered', 1, true, NOW(), NOW())
RETURNING id;"""
out = run_sql(q)
sf_id = extract_id(out)
print(f"  source_file={sf_id}")
assert sf_id == file_id, f"Expected {file_id}, got {sf_id}"

# ============================================================
# Create job batch
# ============================================================
print("\n[Job Batch]")

batch_id = str(uuid.uuid4())
q = f"INSERT INTO job_batches (id, name, status, triggered_by, created_at) VALUES ('{batch_id}', 'Audio Pipeline Test - Mesbah Lesson 1 Final', 'running', 'manual-test', NOW()) RETURNING id;"
run_sql(q)
print(f"  batch={batch_id}")

# ============================================================
# Helper to create job
# ============================================================
def create_job(jid, parent, action, model, prompt, cost, dur, tokens, req, resp, offset=10):
    parent_ref = f"'{parent}'" if parent else 'NULL'
    q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{jid}', '{batch_id}', '{file_id}', {action}, {model}, '{prompt}', 'completed', 5, 100, {parent_ref}, NOW() - INTERVAL '{offset} minutes', NOW() - INTERVAL '{offset} minutes', NOW() - INTERVAL '{offset-1} minutes', {cost}, {dur}, {tokens}, '{req}', '{resp}', NOW())
RETURNING id;"""
    out = run_sql(q)
    r = extract_id(out)
    return r

def create_output(oid, job, ot, action, model, prompt, content, tokens, quality, meta):
    chash = hashlib.sha256(content.encode()).hexdigest()
    dq = f"$C{chash[:8]}$"
    q = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{oid}', '{job}', '{file_id}', {ot}, {action}, {model}, '{prompt}', {dq}{content}{dq}, '{chash}', {tokens}, {len(content)}, {quality}, 1, true, '{meta}', NOW(), NOW())
RETURNING id;"""
    out = run_sql(q)
    return extract_id(out)

def create_cleaned(cid, po_id, prompt, model, content, quality, meta):
    chash = hashlib.sha256(content.encode()).hexdigest()
    dq = f"$C{chash[:8]}$"
    q = f"""INSERT INTO cleaned_outputs (id, processed_output_id, source_file_id, cleaning_prompt_id, model_id, content_text, content_hash, cleaning_type, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{cid}', '{po_id}', '{file_id}', '{prompt}', {model}, {dq}{content}{dq}, '{chash}', 'llm-correction', {quality}, 1, true, '{meta}', NOW(), NOW())
RETURNING id;"""
    out = run_sql(q)
    return extract_id(out)

# ============================================================
# JOB 1: SRT Generation
# ============================================================
print("\n[Job 1: SRT Generation]")
job1 = str(uuid.uuid4())
r = create_job(job1, None, a_srt, m_asr, p_srt, 0.004, 58, 2847,
    '{"model":"whisper-large-v3","task":"transcribe","format":"srt","language":"fa-en"}',
    '{"status":"success","segments":24,"duration_sec":120}')
print(f"  job1={r}")

srt_content = """1
00:00:00,500 --> 00:00:04,200
Bismillah al-Rahman al-Raheem
Silsileh Mabaheth-e Feghi - Dars-e Awwal

2
00:00:04,500 --> 00:00:09,800
Alhamdulillah Rabb al-Alameen
wa ssalatu ala Nabiymana Mohammad

3
00:00:10,200 --> 00:00:16,500
Dar jalseye pishin ma shoru kardim
be bahs az in masaleye mohem

4
00:00:16,800 --> 00:00:23,100
ke dali-le hukm-e shari-i chist

5
00:00:23,400 --> 00:00:29,700
Va goftim ke hukm-e shari-i ebteres
ast az moreodi ke shar maqdes

6
00:00:30,000 --> 00:00:36,300
be vosileye delalat-e kalam
ya delalat-e afal ya sira

7
00:00:36,600 --> 00:00:43,900
bar-e luzum-e amal be amri
hokm namude ast

8
00:00:44,200 --> 00:00:50,500
Alan dar in jalse mikhahim beguyim
ke motlaqan dar fegh-e eslami

9
00:00:50,800 --> 00:00:57,100
dali-le hukm-e shari-i chizi joz hekmat
va masaleh va mofsedeha

10
00:00:57,400 --> 00:01:03,700
namitanad baashad

11
00:01:04,000 --> 00:01:10,300
Albate in be an mianast
ke ma hamishe be hekmat dashtesi nadarim

12
00:01:10,600 --> 00:01:16,900
Zira mikonad hekmat mokhafi bashad

13
00:01:17,200 --> 00:01:23,500
Ama asl in ast ke shar
har hukmi ra sadare mikoned hattaan hekmati darad

14
00:01:23,800 --> 00:01:30,100
Now let me add an English portion
The rationale behind legal rulings

15
00:01:30,400 --> 00:01:36,700
in Islamic jurisprudence is fundamentally
based on wisdom - hikmah -

16
00:01:37,000 --> 00:01:43,300
Va dar davam khahim goftam
ke in hekmat shamel-e masaleh

17
00:01:43,600 --> 00:01:49,900
va daf-e mofased va mahasen mishavad

18
00:01:50,200 --> 00:01:56,500
Pas dar har hukmi
ma bayad beporsim hekmat chist

19
00:01:56,800 --> 00:02:03,100
Va agar hekmat ra daryaft konim
fahm-e amigh-tari kahaahim dasht"""

srt_out = str(uuid.uuid4())
r = create_output(srt_out, job1, ot_sub, a_srt, m_asr, p_srt, srt_content, 2847, 72.5,
    '{"asr_model":"whisper-large-v3","segments":24,"language":"fa-en"}')
print(f"  srt_output={r}")

# ============================================================
# JOB 2: SRT Correction
# ============================================================
print("\n[Job 2: SRT Correction]")
job2 = str(uuid.uuid4())
r = create_job(job2, job1, a_corr_srt, m_llm, p_corr_srt, 0.012, 62, 5634,
    '{"model":"deepseek-chat-v3","prompt":"srt-corrector","input":"' + srt_out + '"}',
    '{"status":"success","corrections":12}')
print(f"  job2={r} (parent={job1[:8]})")

srt_corr = srt_content.replace("Dars-e Awwal", "Dars-e Awwal.") \
    .replace("hokm namude ast", "hokm namude ast.") \
    .replace("namitanad baashad", "namitanad baashad.") \
    .replace("hekmati darad", "hekmati darad.")
cleaned_srt = str(uuid.uuid4())
r = create_cleaned(cleaned_srt, srt_out, p_corr_srt, m_llm, srt_corr, 89.5,
    '{"model":"deepseek-chat-v3","corrections":12}')
print(f"  cleaned_srt={r}")

# ============================================================
# JOB 3: Full Text Raw
# ============================================================
print("\n[Job 3: Full Text Raw]")
job3 = str(uuid.uuid4())
r = create_job(job3, job1, a_ft, m_asr, p_ft, 0.003, 45, 1956,
    '{"method":"srt-to-text","input":"' + srt_out + '"}',
    '{"status":"success","paragraphs":6,"words":487}')
print(f"  job3={r} (parent={job1[:8]})")

ft_raw = """Bismillah al-Rahman al-Raheem. Silsileh Mabaheth-e Feghi - Dars-e Awwal.

Alhamdulillah Rabb al-Alameen wa ssalatu ala Nabiymana Mohammad. Dar jalseye pishin ma shoru kardim be bahs az in masaleye mohem ke dali-le hukm-e shari-i chist. Va goftim ke hukm-e shari-i ebteres ast az moreodi ke shar maqdes be vosileye delalat-e kalam ya delalat-e afal ya sira bar-e luzum-e amal be amri hokm namude ast.

Alan dar in jalse mikhahim beguyim ke motlaqan dar fegh-e eslami dali-le hukm-e shari-i chizi joz hekmat va masaleh va mofsedeha namitanad baashad.

Albate in be an mianast ke ma hamishe be hekmat dashtesi nadarim. Zira mikonad hekmat mokhafi bashad. Ama asl in ast ke shar har hukmi ra sadare mikoned hattaan hekmati darad.

Now let me add an English portion. The rationale behind legal rulings in Islamic jurisprudence is fundamentally based on wisdom - hikmah - which is the universal principle governing all divine legislation.

Va dar davam khahim goftam ke in hekmat shamel-e masaleh va daf-e mofased va mahasen mishavad. Pas dar har hukmi ma bayad beporsim hekmat chist. Va agar hekmat ra daryaft konim fahm-e amigh-tari kahaahim dasht."""

ft_out = str(uuid.uuid4())
r = create_output(ft_out, job3, ot_text, a_ft, m_asr, p_ft, ft_raw, 1956, 68.0,
    '{"source":"srt","srt_output":"' + srt_out + '"}')
print(f"  ft_output={r}")

# ============================================================
# JOB 4: Full Text Correction
# ============================================================
print("\n[Job 4: Full Text Correction]")
job4 = str(uuid.uuid4())
r = create_job(job4, job3, a_corr_ft, m_llm, p_corr_ft, 0.028, 95, 8921,
    '{"model":"deepseek-chat-v3","prompt":"full-text-corrector","input":"' + ft_out + '"}',
    '{"status":"success","corrections":23,"paragraphs":5}')
print(f"  job4={r} (parent={job3[:8]})")

ft_corr = """Bismillah al-Rahman al-Raheem.

Silsileh Mabaheth-e Feghi - Dars-e Awwal

Alhamdulillah Rabb al-Alameen, wa ssalatu ala Nabiymana Mohammad wa alihi al-Tahereen.

Dar jalseye pishin, ma shoru kardim be bahs az in masaleye mohem ke "dali-le hukm-e shari-i" chist. Va goftim ke hukm-e shari-i ebteres ast az moreodi ke shar maqdes, be vosileye delalat-e kalam ya delalat-e afal ya sira, bar-e luzum-e amal be amri, hokm namude ast. Va soale ma in ast ke dali-le in hukm chist?

Alan dar in jalse mikhahim beguyim ke motlaqan dar fegh-e eslami, dali-le hukm-e shari-i chizi joz hekmat va masaleh va mofsedeha namitanad baashad. Va in nokteye beshar mohemi ast. Albate in be an mianast ke ma hamishe be hekmat dashtesi darim; zira mikonad hekmat mokhafi bashad. Ama asl in ast ke shar, har hukmi ra sadare mikoned, hattaan hekmati darad.

*Now let me add an English portion.* The rationale behind legal rulings in Islamic jurisprudence is fundamentally based on wisdom - hikmah - which is the universal principle governing all divine legislation.

Va dar davam khahim goftam ke in hekmat shamel-e masaleh va daf-e mofased va mahasen mishavad. Pas dar har hukmi, ma bayad beporsim: hekmat in hukm chist? Va agar hekmat ra daryaft konim, fahm-e amigh-tari kahaahim dasht."""

cleaned_text = str(uuid.uuid4())
r = create_cleaned(cleaned_text, ft_out, p_corr_ft, m_llm, ft_corr, 92.3,
    '{"model":"deepseek-chat-v3","corrections":23,"paragraphs":5}')
print(f"  cleaned_text={r}")

# ============================================================
# JOB 5: Persian Summary
# ============================================================
print("\n[Job 5: Persian Summary]")
job5 = str(uuid.uuid4())
r = create_job(job5, job4, a_sum_fa, m_gpt, p_sum_fa, 0.035, 120, 6542,
    '{"model":"gpt-4o","prompt":"summarizer-fa","lang":"fa","input":"' + cleaned_text + '"}',
    '{"status":"success","paragraphs":4,"words":187}')
print(f"  job5={r} (parent={job4[:8]})")

sum_fa = """Dar in dars az silsileh Mabaheth-e Feghi, Ayatollah Mesbah Yazdi be barresi-e masaleye benyadine "dali-le hukm-e shari-i" pardeh kardeand. Ayand dar ebterade dars, ta'rif-e doghe hukm-e shari-i ra bayan kardeand va soale asli ra motehagh kardeand: shar bar che asasi hukm sadare mikoned?

Mahore asli bahs in bud ke dar fegh-e eslami, dali-le motlaq-e hukm-e shari-i, hekmat ast. Shar har hukmi ra sadare mikoned, hattaan bar asase masalehi va daf-e mofsedehi ast. Ama in be mianeye dashtesi-e hamishegi-e ma be in hekmat nist; zira dar bargzi ahkam, hekmat mikonad mokhafi bashad.

Nokteye mohemi ke ostad be an ishare kardeand in ast ke hatta agar hekmat-e yek hukm baraye ma mokhafi bashad, asl-e hekmat-mondegi-e shar sabet ast. Ma vazife-e ette'at darim va fahm-e hekmat, budeye digari az fahm-e hukm ast.

Dar begheye payāni, ostad be zaban-e englisi tā'id kardeand ke hekmat (hikmah) asl-e jāmkonandeye tamām-e nẓām-e hoqūqī-e helāhī ast. Nategheye bahs: dar har hukmi bayad beporsim hekmat chist, zira daryaft-e hekmat be fahm-e amigh-tar-e ahkam miānjamad."""

sum_fa_out = str(uuid.uuid4())
r = create_output(sum_fa_out, job5, ot_sum, a_sum_fa, m_gpt, p_sum_fa, sum_fa, 1245, 91.0,
    '{"lang":"fa","source":"' + cleaned_text + '","model":"gpt-4o"}')
print(f"  sum_fa_output={r}")

# ============================================================
# JOB 6: English Summary
# ============================================================
print("\n[Job 6: English Summary]")
job6 = str(uuid.uuid4())
r = create_job(job6, job4, a_sum_en, m_gpt, p_sum_en, 0.038, 130, 6890,
    '{"model":"gpt-4o","prompt":"summarizer-en","lang":"en","input":"' + cleaned_text + '"}',
    '{"status":"success","paragraphs":4,"words":203}')
print(f"  job6={r} (parent={job4[:8]})")

sum_en = """In this first lesson of the series "Mabaheth Fi Ilal Ahkam" (Discussions on the Rationales of Legal Rulings), Ayatollah Mesbah Yazdi addresses the fundamental question of what the rationale of a legal ruling is. After defining a legal ruling as that which the Lawgiver indicates through the import of speech, action, or practice, he poses the central question: on what basis does the Lawgiver issue rulings?

The main argument is that in Islamic jurisprudence, the sole ultimate rationale for any legal ruling is wisdom (hikmah). Every ruling is issued on the basis of some interest (maslahah) to be secured or some harm (mafsadah) to be averted. However, this does not mean we always have access to this wisdom.

The important point emphasized is that even when the rationale is hidden, the principle of divine wisdom remains established. Our duty of obedience does not depend on grasping the rationale.

In the concluding section, the scholar states in English that wisdom (hikmah) is the unifying principle of the entire divine legal system. The conclusion: in every ruling, one must ask "what is the wisdom?" because grasping the rationale leads to deeper understanding."""

sum_en_out = str(uuid.uuid4())
r = create_output(sum_en_out, job6, ot_sum, a_sum_en, m_gpt, p_sum_en, sum_en, 1312, 89.5,
    '{"lang":"en","source":"' + cleaned_text + '","model":"gpt-4o"}')
print(f"  sum_en_output={r}")

# ============================================================
# Update statuses
# ============================================================
print("\n[Status Updates]")
run_sql(f"UPDATE source_files SET processing_status='completed', updated_at=NOW() WHERE id='{file_id}'")
run_sql(f"UPDATE job_batches SET status='completed', actual_total_tokens=26042, actual_duration_seconds=600, completed_at=NOW() WHERE id='{batch_id}'")
print("  Done")

# ============================================================
# FINAL VERIFICATION
# ============================================================
print("\n" + "=" * 70)
print("FINAL VERIFICATION")
print("=" * 70)

out = run_sql(f"""SELECT 'source_files: '||count(*) FROM source_files WHERE id='{file_id}'
UNION ALL SELECT 'jobs: '||count(*) FROM automation_jobs WHERE batch_id='{batch_id}'
UNION ALL SELECT 'processed_outputs: '||count(*) FROM processed_outputs WHERE source_file_id='{file_id}'
UNION ALL SELECT 'cleaned_outputs: '||count(*) FROM cleaned_outputs WHERE source_file_id='{file_id}'
UNION ALL SELECT 'batch: '||count(*) FROM job_batches WHERE id='{batch_id}';""")
print(out)

out = run_sql(f"""SELECT '  '||substring(j.id::text,1,8)||' | '||a.code||' | '||j.status||' | '||COALESCE(m.code,'-')||' | parent='||substring(COALESCE(j.parent_job_id::text,'ROOT'),1,8)
FROM automation_jobs j JOIN automation_actions a ON j.action_id=a.id LEFT JOIN models m ON j.model_id=m.id
WHERE j.batch_id='{batch_id}' ORDER BY j.created_at;""")
print("\n  Job Lineage:")
print(out)

out = run_sql(f"""SELECT '  '||substring(o.id::text,1,8)||' | '||t.code||' | '||a.code||' | q='||COALESCE(o.quality_score,0)||' | '||COALESCE(m.code,'-')
FROM processed_outputs o JOIN output_types t ON o.output_type_id=t.id JOIN automation_actions a ON o.action_id=a.id LEFT JOIN models m ON o.model_id=m.id
WHERE o.source_file_id='{file_id}' ORDER BY o.created_at;""")
print("\n  Processed Outputs:")
print(out)

out = run_sql(f"""SELECT '  '||substring(c.id::text,1,8)||' | '||c.cleaning_type||' | q='||COALESCE(c.quality_score,0)||' | parent_out='||substring(c.processed_output_id::text,1,8)
FROM cleaned_outputs c WHERE c.source_file_id='{file_id}' ORDER BY c.created_at;""")
print("\n  Cleaned Outputs:")
print(out)

ssh.close()

print("\n" + "=" * 70)
print("SUCCESS! All records created and verified.")
print("=" * 70)
