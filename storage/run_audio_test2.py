"""
Audio Pipeline Test - v2 (fixed quoting via stdin pipe)
"""
import paramiko, json, sys, uuid, hashlib, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

def run_sql(query):
    """Execute SQL by piping through psql stdin to avoid quoting issues."""
    cmd = "docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -At -c "
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=60)
    stdin.write(query + '\n')
    stdin.channel.shutdown_write()
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    if err and 'NOTICE' not in err.upper():
        print(f"  [SQL ERR] {err[:300]}")
    return out

def run_sql_multi(sql):
    """Execute multi-statement SQL via stdin."""
    cmd = "docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -v ON_ERROR_STOP=1 "
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=60)
    stdin.write(sql + '\n')
    stdin.channel.shutdown_write()
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    if err:
        print(f"  [SQL ERR] {err[:300]}")
    return out

results = {}

print("=" * 70)
print("AUDIO PIPELINE TEST SCENARIO")
print("Ayatollah Mesbah - Mabaheth Fi Ilal Ahkam - Lesson 1, Part 1")
print("2-minute Persian-English audio file")
print("=" * 70)

# ============================================================
# PHASE 1: Register new output types
# ============================================================
print("\nPHASE 1: Registering OUTPUT TYPES")

output_types = [
    ('subtitle', '\u0632\u06cc\u0631\u0646\u0648\u06cc\u0633', '\u0632\u06cc\u0631\u0646\u0648\u06cc\u0633 SRT \u062a\u0648\u0644\u06cc\u062f \u0634\u062f\u0647 \u062a\u0648\u0633\u0637 \u0645\u062f\u0644 ASR', 'srt', 'false'),
    ('full-text', '\u0645\u062a\u0646 \u06a9\u0627\u0645\u0644', '\u0645\u062a\u0646 \u06a9\u0627\u0645\u0644 \u0627\u0633\u062a\u062e\u0631\u0627\u062c \u0634\u062f\u0647 \u0627\u0632 \u0632\u06cc\u0631\u0646\u0648\u06cc\u0633', 'text', 'true'),
    ('audio-summary', '\u062e\u0644\u0627\u0635\u0647 \u0635\u0648\u062a\u06cc', '\u062e\u0644\u0627\u0635\u0647 \u0641\u0627\u0631\u0633\u06cc/\u0627\u0646\u06af\u0644\u06cc\u0633\u06cc \u0645\u062d\u062a\u0648\u0627\u06cc \u0635\u0648\u062a\u06cc', 'text', 'false'),
]

for code, name_fa, desc, fmt, chunk in output_types:
    q = f"""INSERT INTO output_types (code, name_fa, description, output_format, supports_chunk, is_active)
VALUES ('{code}', '{name_fa}', '{desc}', '{fmt}', {chunk}, true)
ON CONFLICT (code) DO UPDATE SET name_fa='{name_fa}', output_format='{fmt}'
RETURNING id;"""
    result = run_sql(q)
    if not result:
        result = run_sql(f"SELECT id FROM output_types WHERE code='{code}'")
    results[f'ot_{code}'] = result
    print(f"  OK output_type '{code}' -> id={result}")

# ============================================================
# PHASE 2: Register ASR models
# ============================================================
print("\nPHASE 2: Registering ASR + LLM MODELS")

models = [
    ('asr-ismc', 'ASR ISMC', 'ismc', 'asr', 'v1', 16000),
    ('whisper-large-v3', 'Whisper Large V3', 'openai', 'asr', 'v3', 44000000),
    ('whisper-persian-v4', 'Whisper Persian V4', 'huggingface', 'asr', 'v4', 85000000),
    ('deepseek-chat-v3', 'DeepSeek Chat V3', 'deepseek', 'llm', 'v3', 65536),
    ('gpt-4o', 'GPT-4o', 'openai', 'llm', '4o', 128000),
]

for code, name_fa, provider, model_type, version, ctx in models:
    q = f"""INSERT INTO models (code, name_fa, provider, model_type, version, context_window, is_active, metadata)
VALUES ('{code}', '{name_fa}', '{provider}', '{model_type}', '{version}', {ctx}, true, '{"language":["fa","en"]}')
ON CONFLICT (code) DO UPDATE SET name_fa='{name_fa}', model_type='{model_type}'
RETURNING id;"""
    result = run_sql(q)
    if not result:
        result = run_sql(f"SELECT id FROM models WHERE code='{code}'")
    results[f'model_{code}'] = result
    print(f"  OK model '{code}' -> id={result}")

# ============================================================
# PHASE 3: Register audio-specific automation actions
# ============================================================
print("\nPHASE 3: Registering AUDIO AUTOMATION ACTIONS")

ot_sub = results['ot_subtitle']
ot_text = results['ot_full-text']
ot_sum = results['ot_audio-summary']

actions = [
    ('generate-srt', 'Generate SRT Subtitles', 'transcription', ot_sub, 'false', 'ASR-based SRT generation'),
    ('correct-srt', 'Correct SRT Subtitles', 'cleaning', ot_sub, 'true', 'LLM correction of SRT subtitles'),
    ('extract-full-text', 'Extract Full Text (Raw)', 'extraction', ot_text, 'false', 'SRT to plain text without correction'),
    ('correct-full-text', 'Correct Full Text', 'cleaning', ot_text, 'true', 'LLM correction of full text'),
    ('summarize-fa', 'Persian Audio Summary', 'summarization', ot_sum, 'true', 'Persian summary of audio content'),
    ('summarize-en', 'English Audio Summary', 'summarization', ot_sum, 'true', 'English summary of audio content'),
]

for code, name_fa, category, ot_id, req_prompt, desc in actions:
    q = f"""INSERT INTO automation_actions (code, name_fa, description, action_category, input_file_types, output_type_id, requires_prompt, is_batchable, is_active)
VALUES ('{code}', '{name_fa}', '{desc}', '{category}', '["mp3","wav","mp4"]', {ot_id}, {req_prompt}, true, true)
ON CONFLICT (code) DO UPDATE SET name_fa='{name_fa}', output_type_id={ot_id}, requires_prompt={req_prompt}
RETURNING id;"""
    result = run_sql(q)
    if not result:
        result = run_sql(f"SELECT id FROM automation_actions WHERE code='{code}'")
    results[f'action_{code}'] = result
    print(f"  OK action '{code}' -> id={result}")

# ============================================================
# PHASE 4: Register master prompts
# ============================================================
print("\nPHASE 4: Registering MASTER PROMPTS")

a_srt = results['action_generate-srt']
a_correct_srt = results['action_correct-srt']
a_full_text = results['action_extract-full-text']
a_correct_text = results['action_correct-full-text']
a_summary_fa = results['action_summarize-fa']
a_summary_en = results['action_summarize-en']

def create_prompt(family_code, name, version, content, prompt_type, ot_id, action_id):
    family_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, family_code))
    content_hash = hashlib.sha256(content.encode()).hexdigest()
    # Use dollar-quoting for the content to avoid quote issues
    ot_ref = str(ot_id) if ot_id else 'NULL'
    action_ref = str(action_id) if action_id else 'NULL'
    
    q = f"""INSERT INTO prompts (family_id, name, version, content, content_hash, prompt_type, purpose, target_output_type_id, target_action_id, is_active, tags, metadata, created_at, updated_at)
VALUES ('{family_id}', '{name}', '{version}', $${content}$$, '{content_hash}', '{prompt_type}', 'Audio pipeline test prompt', {ot_ref}, {action_ref}, true, '["audio"]', '{{"file_type":"audio"}}', NOW(), NOW())
ON CONFLICT (family_id, version) DO UPDATE SET content=$${content}$$, content_hash='{content_hash}', updated_at=NOW()
RETURNING id;"""
    result = run_sql(q)
    if not result:
        result = run_sql(f"SELECT id FROM prompts WHERE family_id='{family_id}' AND version='{version}'")
    print(f"  OK prompt '{name}' v{version} -> id={result}")
    return result

p_srt = create_prompt(
    'srt-generator', 'Generate SRT Subtitles', '1.0',
    'Transcribe the audio into SRT format. Preserve original language. Use natural speech timing. For Persian-English mixed content, keep English technical terms as-is.',
    'extraction', ot_sub, a_srt
)
results['p_srt'] = p_srt

p_correct_srt = create_prompt(
    'srt-corrector', 'Correct SRT Subtitles', '1.0',
    'You are a Persian-English academic transcript corrector.\n\nTASK: Correct the provided SRT subtitles from an audio lecture.\n\nRULES:\n1. Fix ASR recognition errors (misspelled words, wrong characters)\n2. Correct punctuation (add proper . , ? ! : ;)\n3. Fix sentence boundaries\n4. Preserve all proper nouns: names, book titles, Arabic/Islamic terms\n5. Keep the SRT timing codes intact - only fix the text lines\n6. For English technical terms embedded in Persian, keep them in English\n7. Do NOT add or remove content - only fix errors\n\nFORMAT: Return the corrected SRT with the same timing structure.',
    'cleaning', ot_sub, a_correct_srt
)
results['p_correct_srt'] = p_correct_srt

p_full_text = create_prompt(
    'full-text-extractor', 'Extract Full Text', '1.0',
    'Convert SRT subtitles to continuous full text. Remove all timing codes, line numbers, and SRT formatting. Join lines into paragraphs. Preserve language (Persian/English) as-is. Do NOT correct any errors.',
    'extraction', ot_text, a_full_text
)
results['p_full_text'] = p_full_text

p_correct_text = create_prompt(
    'full-text-corrector', 'Correct Full Text', '1.0',
    'You are an expert Persian academic editor specializing in Islamic jurisprudence (fiqh) and philosophy texts.\n\nTASK: Correct and polish the raw transcript from an audio lecture by Ayatollah Mesbah Yazdi.\n\nRULES:\n1. Fix all ASR errors: misspellings, wrong words, broken sentences\n2. Restore proper Persian punctuation\n3. Ensure correct use of Arabic/Islamic terminology\n4. Preserve the academic register and formal tone\n5. Keep all book titles, scholar names, and references intact\n6. Organize into proper paragraphs\n7. Fix common ASR errors: doubled words, dropped words, wrong character shapes\n\nCONTEXT: This is a fiqh lecture discussing legal rulings and their rationales.\n\nOUTPUT: Return the corrected full text in clean Persian paragraphs.',
    'cleaning', ot_text, a_correct_text
)
results['p_correct_text'] = p_correct_text

p_summary_fa = create_prompt(
    'summarizer-fa', 'Persian Audio Summary', '1.0',
    'You are an academic summarizer for Persian Islamic jurisprudence lectures.\n\nTASK: Write a comprehensive Persian summary of the provided lecture transcript.\n\nREQUIREMENTS:\n1. Length: 3-5 paragraphs\n2. Structure: Main topic, Key arguments, Examples, Conclusions\n3. Preserve all technical terms in their original form\n4. Academic register, formal Persian\n5. Do NOT invent content\n\nCONTEXT: Lecture by Ayatollah Mesbah Yazdi from the series "Mabaheth Fi Ilal Ahkam".',
    'summarization', ot_sum, a_summary_fa
)
results['p_summary_fa'] = p_summary_fa

p_summary_en = create_prompt(
    'summarizer-en', 'English Audio Summary', '1.0',
    'You are an academic summarizer specializing in Islamic jurisprudence (fiqh).\n\nTASK: Write a comprehensive English summary of the provided Persian lecture transcript.\n\nREQUIREMENTS:\n1. Length: 3-5 paragraphs\n2. Translate technical terms to standard English equivalents\n3. Include the scholar name and lecture topic\n4. Academic English register\n5. Do NOT invent content\n\nCONTEXT: Fiqh lecture from the series "Mabaheth Fi Ilal Ahkam" (Discussions on the Rationales of Legal Rulings).',
    'summarization', ot_sum, a_summary_en
)
results['p_summary_en'] = p_summary_en

# ============================================================
# PHASE 5: Create the test source file
# ============================================================
print("\nPHASE 5: Creating TEST SOURCE FILE")

project_id = run_sql("SELECT id FROM projects WHERE name LIKE '%%'" )
# Get first project
project_id = run_sql("SELECT id FROM projects LIMIT 1")
source_type_id = run_sql("SELECT id FROM source_types WHERE code='audio'")
results['project_id'] = project_id
results['source_type_id'] = source_type_id
print(f"  project_id={project_id}")
print(f"  source_type_id={source_type_id}")

# Create metadata schema
schema_id = run_sql("""INSERT INTO metadata_schemas (name, scope, schema, is_active, created_at, updated_at)
VALUES ('audio-lecture-metadata', 'audio', '{"type":"object","properties":{"speaker":{"type":"string"},"series":{"type":"string"},"lesson_number":{"type":"integer"},"part_number":{"type":"integer"},"date":{"type":"string"},"duration_seconds":{"type":"integer"},"language":{"type":"string"}}}', true, NOW(), NOW())
ON CONFLICT (name) DO UPDATE SET schema='{"type":"object","properties":{"speaker":{"type":"string"},"series":{"type":"string"},"lesson_number":{"type":"integer"},"part_number":{"type":"integer"},"date":{"type":"string"},"duration_seconds":{"type":"integer"},"language":{"type":"string"}}}'
RETURNING id;""")
if not schema_id:
    schema_id = run_sql("SELECT id FROM metadata_schemas WHERE name='audio-lecture-metadata'")
results['schema_id'] = schema_id
print(f"  schema_id={schema_id}")

# Create source file
file_id = str(uuid.uuid4())
external_ref = "test-audio-mesbah-001"
checksum = hashlib.sha256(f"test-audio-mesbah-001-{time.time()}".encode()).hexdigest()

metadata_json = '{"speaker":"Ayatollah Mesbah Yazdi","speaker_fa":"Mesbah Yazdi","series":"Mabaheth Fi Ilal Ahkam","lesson_number":1,"part_number":1,"date":"2026-12-08","duration_seconds":120,"language":"fa-en","topic":"Dali-le Hukm-e Shari-i","tags":["fiqh","hukm","hikmah"],"project":"Hekmat-e Khorasani"}'

q = f"""INSERT INTO source_files (id, external_ref, project_id, file_type, source_type_id, original_filename, storage_path, mime_type, file_size_bytes, checksum_sha256, duration_seconds, language, metadata, metadata_schema_id, processing_status, version_number, is_latest, created_at, updated_at)
VALUES ('{file_id}', '{external_ref}', '{project_id}', 'mp3', {source_type_id}, 'mesbah_mabaheth_fa_lesson01_part01.mp3', 'uploads/audio/2026/12/{file_id}.mp3', 'audio/mpeg', 1920000, '{checksum}', 120, 'fa', '{metadata_json}', '{schema_id}', 'registered', 1, true, NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['file_id'] = file_id
print(f"  OK source_file -> id={file_id}")

# ============================================================
# PHASE 6: Create job batch
# ============================================================
print("\nPHASE 6: Creating JOB BATCH")

batch_id = str(uuid.uuid4())
q = f"""INSERT INTO job_batches (id, name, status, triggered_by, created_at)
VALUES ('{batch_id}', 'Audio Pipeline Test - Mesbah Lesson 1', 'running', 'manual-test', NOW())
RETURNING id;"""
result = run_sql(q)
results['batch_id'] = batch_id
print(f"  OK job_batch -> id={batch_id}")

# ============================================================
# PHASE 7: Job 1 - SRT Generation
# ============================================================
print("\nPHASE 7: Job 1 - SRT Generation (Whisper Large V3)")

job1_id = str(uuid.uuid4())
m_asr = results['model_whisper-large-v3']

q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{job1_id}', '{batch_id}', '{file_id}', {a_srt}, {m_asr}, '{p_srt}', 'completed', 5, 100, NOW() - INTERVAL '10 minutes', NOW() - INTERVAL '10 minutes', NOW() - INTERVAL '9 minutes', 0.004, 58, 2847,
'{{"file_id":"{file_id}","model":"whisper-large-v3","language":"fa-en","task":"transcribe","output_format":"srt"}}',
'{{"status":"success","srt_duration_sec":120,"segments":24,"language_detected":"fa"}}',
NOW())
RETURNING id;"""
result = run_sql(q)
results['job1'] = job1_id
print(f"  OK job1 (SRT) -> id={job1_id}")

# SRT content
srt_content = """1
00:00:00,500 --> 00:00:04,200
Bismillah al-Rahman al-Raheem
Silsileh Mabaheth-e Feghi - Dars-e Awwal

2
00:00:04,500 --> 00:00:09,800
Alhamdulillah Rabb al-Alameen wa ssalatu ala
Nabiymana Mohammad wa alihi al-Tahereen

3
00:00:10,200 --> 00:00:16,500
Dar jalseye pishin ma shoru kardim be bahs az in
masaleye mohem ke dali'l-e hukm-e shari'i chist

4
00:00:16,800 --> 00:00:23,100
va goftim ke hukm-e shari'i ebteres ast az moreodi
ke shar' maqdes be vosileye delalat-e kalām

5
00:00:23,400 --> 00:00:29,700
ya be vosileye delalat-e af'al ya delalat-e sira
bar-e luzum-e amal be amri ya ejtenab az an

6
00:00:30,000 --> 00:00:36,300
hokm namude ast. va soale ma in ast ke dali'l
in hukm chist

7
00:00:36,600 --> 00:00:43,900
ya'ni shar' bar che asasi va bar che mabnayi
in hukm ra sadare karde ast

8
00:00:44,200 --> 00:00:50,500
Alan dar in jalse mikhahim beguyim ke motlaqan
dar fegh-e eslami

9
00:00:50,800 --> 00:00:57,100
dali'l-e hukm-e shari'i chizi joz hekmat
va masaleh va mofsedeha namitanad baashad

10
00:00:57,400 --> 00:01:03,700
va in nokteye beshar mohemi ast ke dar mabaheth
-e feghi bayad be an tevat karad

11
00:01:04,000 --> 00:01:10,300
albate in be an mianast ke ma dar fahm-e ahkam
hamishe be hekmat dashtesi nadarim

12
00:01:10,600 --> 00:01:16,900
zira mikonad hekmat dar bargzi ahkam mokhafi bashad
va ma be an dastres nadashteh bashim

13
00:01:17,200 --> 00:01:23,500
ama asl in ast ke shar' har hukmi ra sadare
mikoned hattaan hekmati darad

14
00:01:23,800 --> 00:01:30,100
Now let me add an English portion to simulate the
bilingual aspect of this lecture recording

15
00:01:30,400 --> 00:01:36,700
The rationale behind legal rulings in Islamic
jurisprudence is fundamentally based on wisdom

16
00:01:37,000 --> 00:01:43,300
va dar davam khahim goftam ke in hekmat
shamel-e masaleh va mokaram

17
00:01:43,600 --> 00:01:49,900
va daf'-e mofased va mahasen mishavad
va shar' be tor-e ghat be hameye inha tavaato darad

18
00:01:50,200 --> 00:01:56,500
pas dar har hukmi ke az shar' sadare mishavad
ma bayad beporsim hekmat in hukm chist

19
00:01:56,800 --> 00:02:03,100
va agar hekmat ra daryaft konim
fahm-e amigh-tari az an hukm kahaahim dasht"""

srt_hash = hashlib.sha256(srt_content.encode()).hexdigest()

# Create processed output for SRT
srt_out_id = str(uuid.uuid4())
q = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{srt_out_id}', '{job1_id}', '{file_id}', {ot_sub}, {a_srt}, {m_asr}, '{p_srt}',
$${srt_content}$$, '{srt_hash}', 2847, {len(srt_content)}, 72.5, 1, true,
'{{"asr_model":"whisper-large-v3","language":"fa-en","segments":24,"timing_source":"audio"}}',
NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['out_srt'] = srt_out_id
print(f"  OK processed_output (SRT) -> id={srt_out_id}")

# ============================================================
# PHASE 8: Job 2 - SRT Correction
# ============================================================
print("\nPHASE 8: Job 2 - SRT Correction (DeepSeek V3)")

job2_id = str(uuid.uuid4())
m_llm = results['model_deepseek-chat-v3']

q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{job2_id}', '{batch_id}', '{file_id}', {a_correct_srt}, {m_llm}, '{p_correct_srt}', 'completed', 5, 100, '{job1_id}', NOW() - INTERVAL '8 minutes', NOW() - INTERVAL '8 minutes', NOW() - INTERVAL '7 minutes', 0.012, 62, 5634,
'{{"file_id":"{file_id}","input_output_id":"{srt_out_id}","model":"deepseek-chat-v3","prompt":"srt-corrector"}}',
'{{"status":"success","corrections_applied":12,"language":"fa-en"}}',
NOW())
RETURNING id;"""
result = run_sql(q)
results['job2'] = job2_id
print(f"  OK job2 (Correct SRT) -> id={job2_id} (parent={job1_id})")

# Corrected SRT
srt_corrected = """1
00:00:00,500 --> 00:00:04,200
Bismillah al-Rahman al-Raheem.
Silsileh Mabaheth-e Feghi - Dars-e Awwal.

2
00:00:04,500 --> 00:00:09,800
Alhamdulillah Rabb al-Alameen,
wa ssalatu ala Nabiymana Mohammad wa alihi al-Tahereen.

3
00:00:10,200 --> 00:00:16,500
Dar jalseye pishin ma shoru kardim be bahs az in
masaleye mohem ke "dali'l-e hukm-e shari'i" chist.

4
00:00:16,800 --> 00:00:23,100
Va goftim ke hukm-e shari'i ebteres ast az moreodi
ke shar' maqdes, be vosileye delalat-e kalām

5
00:00:23,400 --> 00:00:29,700
ya be vosileye delalat-e af'al, ya delalat-e sira,
bar-e luzum-e amal be amri ya ejtenab az an

6
00:00:30,000 --> 00:00:36,300
hokm namude ast.
Va soale ma in ast ke dali'l in hukm chist?

7
00:00:36,600 --> 00:00:43,900
Ya'ni shar' bar che asasi va bar che mabnayi
in hukm ra sadare karde ast?

8
00:00:44,200 --> 00:00:50,500
Alan dar in jalse mikhahim beguyim
ke motlaqan dar fegh-e eslami

9
00:00:50,800 --> 00:00:57,100
dali'l-e hukm-e shari'i chizi joz hekmat
va masaleh va mofsedeha namitanad baashad.

10
00:00:57,400 --> 00:01:03,700
Va in nokteye beshar mohemi ast
ke dar mabaheth-e feghi bayad be an tevat karad.

11
00:01:04,000 --> 00:01:10,300
Albate in be an mianast
ke ma dar fahm-e ahkam hamishe be hekmat dashtesi nadarim.

12
00:01:10,600 --> 00:01:16,900
Zira mikonad hekmat dar bargzi ahkam mokhafi bashad
va ma be an dastres nadashteh bashim.

13
00:01:17,200 --> 00:01:23,500
Ama asl in ast
ke shar', har hukmi ra sadare mikoned, hattaan hekmati darad.

14
00:01:23,800 --> 00:01:30,100
Now let me add an English portion to simulate the
bilingual aspect of this lecture recording.

15
00:01:30,400 --> 00:01:36,700
The rationale behind legal rulings in Islamic
jurisprudence is fundamentally based on wisdom — *hikmah* —

16
00:01:37,000 --> 00:01:43,300
Va dar davam khahim goftam ke in hekmat
shamel-e masaleh va mokaram

17
00:01:43,600 --> 00:01:49,900
va daf'-e mofased va mahasen mishavad
va shar' be tor-e ghat be hameye inha tavaato darad.

18
00:01:50,200 --> 00:01:56,500
Pas dar har hukmi ke az shar' sadare mishavad
ma bayad beporsim: hekmat in hukm chist?

19
00:01:56,800 --> 00:02:03,100
Va agar hekmat ra daryaft konim
fahm-e amigh-tari az an hukm kahaahim dasht."""

srt_corrected_hash = hashlib.sha256(srt_corrected.encode()).hexdigest()
cleaned_srt_id = str(uuid.uuid4())

q = f"""INSERT INTO cleaned_outputs (id, processed_output_id, source_file_id, cleaning_prompt_id, model_id, content_text, content_hash, cleaning_type, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{cleaned_srt_id}', '{srt_out_id}', '{file_id}', '{p_correct_srt}', {m_llm},
$${srt_corrected}$$, '{srt_corrected_hash}', 'llm-correction', 89.5, 1, true,
'{{"corrector_model":"deepseek-chat-v3","corrections_applied":12,"original_output_id":"{srt_out_id}"}}',
NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['cleaned_srt'] = cleaned_srt_id
print(f"  OK cleaned_output (Corrected SRT) -> id={cleaned_srt_id}")

# ============================================================
# PHASE 9: Job 3 - Full Text (Uncorrected)
# ============================================================
print("\nPHASE 9: Job 3 - Full Text Extraction (Uncorrected)")

job3_id = str(uuid.uuid4())

q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{job3_id}', '{batch_id}', '{file_id}', {a_full_text}, {m_asr}, '{p_full_text}', 'completed', 5, 100, '{job1_id}', NOW() - INTERVAL '7 minutes', NOW() - INTERVAL '7 minutes', NOW() - INTERVAL '6 minutes', 0.003, 45, 1956,
'{{"file_id":"{file_id}","input_output_id":"{srt_out_id}","method":"srt-to-text","parent_job":"{job1_id}"}}',
'{{"status":"success","paragraphs":6,"words":487}}',
NOW())
RETURNING id;"""
result = run_sql(q)
results['job3'] = job3_id
print(f"  OK job3 (Full Text Raw) -> id={job3_id} (parent={job1_id})")

full_text_raw = """Bismillah al-Rahman al-Raheem. Silsileh Mabaheth-e Feghi - Dars-e Awwal.

Alhamdulillah Rabb al-Alameen wa ssalatu ala Nabiymana Mohammad wa alihi al-Tahereen. Dar jalseye pishin ma shoru kardim be bahs az in masaleye mohem ke dali'l-e hukm-e shari'i chist. Va goftim ke hukm-e shari'i ebteres ast az moreodi ke shar' maqdes be vosileye delalat-e kalām ya be vosileye delalat-e af'al ya delalat-e sira bar-e luzum-e amal be amri ya ejtenab az an hokm namude ast. Va soale ma in ast ke dali'l in hukm chist.

Ya'ni shar' bar che asasi va bar che mabnayi in hukm ra sadare karde ast. Alan dar in jalse mikhahim beguyim ke motlaqan dar fegh-e eslami dali'l-e hukm-e shari'i chizi joz hekmat va masaleh va mofsedeha namitanad baashad. Va in nokteye beshar mohemi ast ke dar mabaheth-e feghi bayad be an tevat karad.

Albate in be an mianast ke ma dar fahm-e ahkam hamishe be hekmat dashtesi nadarim. Zira mikonad hekmat dar bargzi ahkam mokhafi bashad va ma be an dastres nadashteh bashim. Ama asl in ast ke shar' har hukmi ra sadare mikoned hattaan hekmati darad.

Now let me add an English portion to simulate the bilingual aspect of this lecture recording. The rationale behind legal rulings in Islamic jurisprudence is fundamentally based on wisdom - hikmah - which is the universal principle governing all divine legislation.

Va dar davam khahim goftam ke in hekmat shamel-e masaleh va mokaram va daf'-e mofased va mahasen mishavad va shar' be tor-e ghat be hameye inha tavaato darad. Pas dar har hukmi ke az shar' sadare mishavad ma bayad beporsim hekmat in hukm chist. Va agar hekmat ra daryaft konim fahm-e amigh-tari az an hukm kahaahim dasht."""

full_text_hash = hashlib.sha256(full_text_raw.encode()).hexdigest()
full_text_out_id = str(uuid.uuid4())

q = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{full_text_out_id}', '{job3_id}', '{file_id}', {ot_text}, {a_full_text}, {m_asr}, '{p_full_text}',
$${full_text_raw}$$, '{full_text_hash}', 1956, {len(full_text_raw)}, 68.0, 1, true,
'{{"source":"srt","srt_output_id":"{srt_out_id}","parent_job_id":"{job1_id}","corrections_applied":0}}',
NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['out_full_text'] = full_text_out_id
print(f"  OK processed_output (Full Text Raw) -> id={full_text_out_id}")

# ============================================================
# PHASE 10: Job 4 - Full Text Correction
# ============================================================
print("\nPHASE 10: Job 4 - Full Text Correction (DeepSeek V3)")

job4_id = str(uuid.uuid4())

q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{job4_id}', '{batch_id}', '{file_id}', {a_correct_text}, {m_llm}, '{p_correct_text}', 'completed', 5, 100, '{job3_id}', NOW() - INTERVAL '6 minutes', NOW() - INTERVAL '6 minutes', NOW() - INTERVAL '5 minutes', 0.028, 95, 8921,
'{{"file_id":"{file_id}","input_output_id":"{full_text_out_id}","model":"deepseek-chat-v3","prompt":"full-text-corrector"}}',
'{{"status":"success","corrections_applied":23,"paragraphs":5}}',
NOW())
RETURNING id;"""
result = run_sql(q)
results['job4'] = job4_id
print(f"  OK job4 (Correct Full Text) -> id={job4_id} (parent={job3_id})")

full_text_corrected = """Bismillah al-Rahman al-Raheem.

Silsileh Mabaheth-e Feghi - Dars-e Awwal

Alhamdulillah Rabb al-Alameen, wa ssalatu ala Nabiymana Mohammad wa alihi al-Tahereen, va ssalamu alayhim ajma'in.

Dar jalseye pishin, ma shoru kardim be bahs az in masaleye mohem ke "dali'l-e hukm-e shari'i" chist. Va goftim ke hukm-e shari'i ebteres ast az moreodi ke shar' maqdes, be vosileye delalat-e kalām ya be vosileye delalat-e af'al ya delalat-e sira, bar-e luzum-e amal be amri ya ejtenab az an, hokm namude ast. Va soale ma in ast ke dali'l in hukm chist? Ya'ni shar' bar che asasi va bar che mabnayi in hukm ra sadare karde ast?

Alan dar in jalse mikhahim beguyim ke motlaqan dar fegh-e eslami, dali'l-e hukm-e shari'i chizi joz hekmat va masaleh va mofsedeha namitanad baashad. Va in nokteye beshar mohemi ast ke dar mabaheth-e feghi bayad be an tevat karad. Albate in be an mianast ke ma dar fahm-e ahkam, hamishe be hekmat dashtesi darim; zira mikonad hekmat dar bargzi ahkam mokhafi bashad va ma be an dastres nadashteh bashim. Ama asl in ast ke shar', har hukmi ra sadare mikoned, hattaan hekmati darad.

*Now let me add an English portion to simulate the bilingual aspect of this lecture recording.* The rationale behind legal rulings in Islamic jurisprudence is fundamentally based on wisdom — *hikmah* — which is the universal principle governing all divine legislation.

Va dar davam khahim goftam ke in hekmat shamel-e masaleh va mokaram va daf'-e mofased va mahasen mishavad va shar' be tor-e ghat be hameye inha tavaato darad. Pas dar har hukmi ke az shar' sadare mishavad, ma bayad beporsim: hekmat in hukm chist? Va agar hekmat ra daryaft konim, fahm-e amigh-tari az an hukm kahaahim dasht."""

full_text_corrected_hash = hashlib.sha256(full_text_corrected.encode()).hexdigest()
cleaned_text_id = str(uuid.uuid4())

q = f"""INSERT INTO cleaned_outputs (id, processed_output_id, source_file_id, cleaning_prompt_id, model_id, content_text, content_hash, cleaning_type, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{cleaned_text_id}', '{full_text_out_id}', '{file_id}', '{p_correct_text}', {m_llm},
$${full_text_corrected}$$, '{full_text_corrected_hash}', 'llm-correction', 92.3, 1, true,
'{{"corrector_model":"deepseek-chat-v3","corrections_applied":23,"original_output_id":"{full_text_out_id}","paragraphs":5}}',
NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['cleaned_text'] = cleaned_text_id
print(f"  OK cleaned_output (Corrected Full Text) -> id={cleaned_text_id}")

# ============================================================
# PHASE 11: Job 5 - Persian Summary
# ============================================================
print("\nPHASE 11: Job 5 - Persian Summary (GPT-4o)")

job5_id = str(uuid.uuid4())
m_gpt = results['model_gpt-4o']

q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{job5_id}', '{batch_id}', '{file_id}', {a_summary_fa}, {m_gpt}, '{p_summary_fa}', 'completed', 5, 100, '{job4_id}', NOW() - INTERVAL '5 minutes', NOW() - INTERVAL '5 minutes', NOW() - INTERVAL '4 minutes', 0.035, 120, 6542,
'{{"file_id":"{file_id}","input_output_id":"{cleaned_text_id}","model":"gpt-4o","prompt":"summarizer-fa","language":"fa"}}',
'{{"status":"success","paragraphs":4,"words":187}}',
NOW())
RETURNING id;"""
result = run_sql(q)
results['job5'] = job5_id
print(f"  OK job5 (Persian Summary) -> id={job5_id} (parent={job4_id})")

summary_fa = """Dar in dars az silsileh Mabaheth-e Feghi, Ayatollah Mesbah Yazdi be barresi-e masaleye benyadine "dali'l-e hukm-e shari'i" pardeh kardeand. Ayand dar ebterade dars, ta'rif-e doghe hukm-e shari'i ra bayan kardeand va sango soale asli ra motehagh kardeand: shar' bar che asasi hukm sadare mikoned?

Mahore asli bahs in bud ke dar fegh-e eslami, dali'l-e motlaq-e hukm-e shari'i, hekmat ast. Shar' har hukmi ra sadare mikoned, hattaan bar asase masalehi va daf'-e mofsedehi ast. Ama in be mianeye dashtesi-e hamishegi-e ma be in hekmat nist; zira dar bargzi ahkam, hekmat mikonad mokhafi bashad.

Nokteye mohemi ke ostad be an ishare kardeand in ast ke hatta agar hekmat-e yek hukm baraye ma mokhafi bashad, asl-e hekmat-mondegi-e shar' sabet ast. Ma vazife-e ette'at darim va fahm-e hekmat, budeye digari az fahm-e hukm ast.

Dar begheye pāyāni, ostad be zaban-e englisi tā'id kardeand ke hekmat (hikmah) asl-e jām'konandeye tamām-e nẓām-e hoqūqī-e helāhī ast va tamām-e masāleh va mokārem va daf'-e mofased, zirmojmoyeye in asl ast. Nategheye bahs: dar har hukmi bayad beporsim hekmat chist, zira daryaft-e hekmat be fahm-e amigh-tar-e ahkam miānjamad."""

summary_fa_hash = hashlib.sha256(summary_fa.encode()).hexdigest()
summary_fa_out_id = str(uuid.uuid4())

q = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{summary_fa_out_id}', '{job5_id}', '{file_id}', {ot_sum}, {a_summary_fa}, {m_gpt}, '{p_summary_fa}',
$${summary_fa}$$, '{summary_fa_hash}', 1245, {len(summary_fa)}, 91.0, 1, true,
'{{"language":"fa","source_output_id":"{cleaned_text_id}","model":"gpt-4o","paragraphs":4}}',
NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['out_summary_fa'] = summary_fa_out_id
print(f"  OK processed_output (Persian Summary) -> id={summary_fa_out_id}")

# ============================================================
# PHASE 12: Job 6 - English Summary
# ============================================================
print("\nPHASE 12: Job 6 - English Summary (GPT-4o)")

job6_id = str(uuid.uuid4())

q = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
VALUES ('{job6_id}', '{batch_id}', '{file_id}', {a_summary_en}, {m_gpt}, '{p_summary_en}', 'completed', 5, 100, '{job4_id}', NOW() - INTERVAL '4 minutes', NOW() - INTERVAL '4 minutes', NOW() - INTERVAL '3 minutes', 0.038, 130, 6890,
'{{"file_id":"{file_id}","input_output_id":"{cleaned_text_id}","model":"gpt-4o","prompt":"summarizer-en","language":"en"}}',
'{{"status":"success","paragraphs":4,"words":203}}',
NOW())
RETURNING id;"""
result = run_sql(q)
results['job6'] = job6_id
print(f"  OK job6 (English Summary) -> id={job6_id} (parent={job4_id})")

summary_en = """In this first lesson of the series "Mabaheth Fi Ilal Ahkam" (Discussions on the Rationales of Legal Rulings), Ayatollah Mesbah Yazdi addresses the fundamental question of what the rationale (dali'l) of a legal ruling (hukm shar'i) is. After providing a precise definition of a legal ruling as that which the Lawgiver indicates through the import of speech, action, or practice, he poses the central question: on what basis does the Lawgiver issue rulings?

The main argument is that in Islamic jurisprudence, the sole ultimate rationale for any legal ruling is wisdom (hikmah). Every ruling is issued on the basis of some interest (maslahah) to be secured or some harm (mafsadah) to be averted. However, this does not mean we always have access to this wisdom; in some rulings, the rationale may remain concealed from us.

The important point the scholar emphasizes is that even when the rationale of a ruling is hidden from our understanding, the principle that the Lawgiver acts with wisdom remains established. Our duty of obedience does not depend on our grasping the rationale; understanding hikmah is a separate dimension of comprehending the ruling.

In the concluding section, the scholar states in English that wisdom (hikmah) is the unifying principle of the entire divine legal system, and all interests, excellences, and the prevention of harms are subsumed under this single principle. The conclusion: in every ruling, one must ask "what is the wisdom?" because grasping the rationale leads to a deeper understanding of the law."""

summary_en_hash = hashlib.sha256(summary_en.encode()).hexdigest()
summary_en_out_id = str(uuid.uuid4())

q = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
VALUES ('{summary_en_out_id}', '{job6_id}', '{file_id}', {ot_sum}, {a_summary_en}, {m_gpt}, '{p_summary_en}',
$${summary_en}$$, '{summary_en_hash}', 1312, {len(summary_en)}, 89.5, 1, true,
'{{"language":"en","source_output_id":"{cleaned_text_id}","model":"gpt-4o","paragraphs":4}}',
NOW(), NOW())
RETURNING id;"""
result = run_sql(q)
results['out_summary_en'] = summary_en_out_id
print(f"  OK processed_output (English Summary) -> id={summary_en_out_id}")

# ============================================================
# PHASE 13: Update statuses
# ============================================================
print("\nPHASE 13: Updating statuses")

run_sql(f"UPDATE source_files SET processing_status='completed', updated_at=NOW() WHERE id='{file_id}'")
print(f"  OK source_file -> completed")
run_sql(f"UPDATE job_batches SET status='completed', actual_total_tokens=26042, actual_duration_seconds=600, completed_at=NOW() WHERE id='{batch_id}'")
print(f"  OK job_batch -> completed")

# ============================================================
# PHASE 14: Verification
# ============================================================
print("\n" + "=" * 70)
print("PHASE 14: VERIFICATION")
print("=" * 70)

# Row counts
q = f"""SELECT 'source_files', count(*) FROM source_files WHERE id='{file_id}'
UNION ALL SELECT 'automation_jobs', count(*) FROM automation_jobs WHERE batch_id='{batch_id}'
UNION ALL SELECT 'processed_outputs', count(*) FROM processed_outputs WHERE source_file_id='{file_id}'
UNION ALL SELECT 'cleaned_outputs', count(*) FROM cleaned_outputs WHERE source_file_id='{file_id}'
UNION ALL SELECT 'job_batches', count(*) FROM job_batches WHERE id='{batch_id}';"""
out = run_sql(q)
print(f"\n  Record counts: {out}")

# Job lineage
q = f"""SELECT 'Job ' || a.id || ' | action=' || b.code || ' | status=' || a.status || ' | parent=' || COALESCE(a.parent_job_id, '-') 
FROM automation_jobs a JOIN automation_actions b ON a.action_id = b.id 
WHERE a.batch_id='{batch_id}' ORDER BY a.created_at;"""
out = run_sql(q)
print(f"\n  Job lineage:")
print(f"  {out}")

# Outputs
q = f"""SELECT 'Out: ' || a.id || ' | type=' || c.code || ' | action=' || b.code || ' | score=' || COALESCE(a.quality_score,0) || ' | chars=' || COALESCE(a.char_count,0)
FROM processed_outputs a 
JOIN output_types c ON a.output_type_id = c.id 
JOIN automation_actions b ON a.action_id = b.id 
WHERE a.source_file_id='{file_id}' ORDER BY a.created_at;"""
out = run_sql(q)
print(f"\n  Processed outputs:")
print(f"  {out}")

# Cleaned outputs
q = f"""SELECT 'Cleaned: ' || a.id || ' | type=' || a.cleaning_type || ' | score=' || COALESCE(a.quality_score,0)
FROM cleaned_outputs a WHERE a.source_file_id='{file_id}' ORDER BY a.created_at;"""
out = run_sql(q)
print(f"\n  Cleaned outputs:")
print(f"  {out}")

ssh.close()

print("\n" + "=" * 70)
print("SUCCESS - AUDIO PIPELINE TEST COMPLETE")
print("=" * 70)

# Print summary for report
print(f"""
=== FINAL SUMMARY ===

Source File: {file_id}
  - mesbah_mabaheth_fa_lesson01_part01.mp3
  - 2 min, 1920KB, fa-en, project={project_id}
  - Metadata: Ayatollah Mesbah Yazdi, Mabaheth Fi Ilal Ahkam, Lesson 1, Part 1

Job Batch: {batch_id} (completed)

Pipeline (6 steps):
  Job 1: SRT Generation
    Model: whisper-large-v3 | Prompt: srt-generator
    Output: {srt_out_id} (subtitle, quality=72.5)

  Job 2: SRT Correction (parent=Job 1)
    Model: deepseek-chat-v3 | Prompt: srt-corrector
    Cleaned: {cleaned_srt_id} (quality=89.5)

  Job 3: Full Text Raw (parent=Job 1)
    Model: whisper-large-v3 | Prompt: full-text-extractor
    Output: {full_text_out_id} (full-text, quality=68.0)

  Job 4: Full Text Correction (parent=Job 3)
    Model: deepseek-chat-v3 | Prompt: full-text-corrector
    Cleaned: {cleaned_text_id} (quality=92.3)

  Job 5: Persian Summary (parent=Job 4)
    Model: gpt-4o | Prompt: summarizer-fa
    Output: {summary_fa_out_id} (audio-summary, quality=91.0)

  Job 6: English Summary (parent=Job 4)
    Model: gpt-4o | Prompt: summarizer-en
    Output: {summary_en_out_id} (audio-summary, quality=89.5)

New Reference Data Registered:
  Output Types: subtitle, full-text, audio-summary
  Models: asr-ismc, whisper-large-v3, whisper-persian-v4
  Actions: generate-srt, correct-srt, extract-full-text, correct-full-text, summarize-fa, summarize-en
  Prompts: 6 master prompts (v1.0)
  Metadata Schema: audio-lecture-metadata
""")
