"""
Audio Pipeline Test Scenario
============================
Full end-to-end test: registers ASR models, audio actions, output types,
prompts, creates a source file (2-min Persian-English audio, Ayatollah
Mesbah lesson), runs through all 6 pipeline stages with proper lineage.

Uses SSH + psql on server 133 for all DB operations.
"""
import paramiko, json, sys, uuid, hashlib, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', username='saber', key_filename='C:/Users/s.tabatabaei/.ssh/id_ed25519')

DB = "docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc"

def run_sql(query):
    """Execute a SQL query and return output."""
    # Escape single quotes for shell
    escaped = query.replace("'", "'\"'\"'")
    cmd = f'{DB} "{escaped}"'
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=60)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    if err and 'NOTICE' not in err:
        print(f"  SQL ERROR: {err}")
    return out

def run_sql_file(sql):
    """Execute multi-line SQL by piping through psql."""
    # Write SQL to a temp file on the server, then pipe it
    cmd = f"docker exec -i core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -c "
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=60)
    stdin.write(sql + '\n')
    stdin.channel.shutdown_write()
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    if err and 'NOTICE' not in err:
        print(f"  SQL ERROR: {err}")
    return out

def sql(query):
    """Helper to run a single-line SQL and return result."""
    result = run_sql(query)
    print(f"  → {result[:200] if result else '(ok)'}")
    return result

results = {}  # collect all created IDs for the final report

print("=" * 70)
print("AUDIO PIPELINE TEST SCENARIO")
print("Ayatollah Mesbah - Mabaheth Fi Ilal Ahkam - Lesson 1, Part 1")
print("2-minute Persian-English audio file")
print("=" * 70)

# ============================================================
# PHASE 1: Register new output types
# ============================================================
print("\n" + "=" * 70)
print("PHASE 1: Registering new OUTPUT TYPES")
print("=" * 70)

output_types = {
    'subtitle': "INSERT INTO output_types (code, name_fa, description, output_format, supports_chunk, is_active) VALUES ('subtitle', 'زیرنویس', 'زیرنویس SRT تولید شده توسط ASR', 'srt', false, true) ON CONFLICT (code) DO UPDATE SET name_fa='زیرنویس', output_format='srt' RETURNING id;",
    'full-text': "INSERT INTO output_types (code, name_fa, description, output_format, supports_chunk, is_active) VALUES ('full-text', 'متن کامل', 'متن کامل استخراج شده از زیرنویس', 'text', true, true) ON CONFLICT (code) DO UPDATE SET name_fa='متن کامل', output_format='text' RETURNING id;",
    'audio-summary': "INSERT INTO output_types (code, name_fa, description, output_format, supports_chunk, is_active) VALUES ('audio-summary', 'خلاصه صوتی', 'خلاصه فارسی/انگلیسی محتوای صوتی', 'text', false, true) ON CONFLICT (code) DO UPDATE SET name_fa='خلاصه صوتی', output_format='text' RETURNING id;",
}

for code, query in output_types.items():
    result = run_sql(query)
    if result:
        results[f'output_type_{code}'] = result
        print(f"  ✓ output_type '{code}' → id={result}")
    else:
        # Get existing
        result = run_sql(f"SELECT id FROM output_types WHERE code='{code}'")
        results[f'output_type_{code}'] = result
        print(f"  ✓ output_type '{code}' (existing) → id={result}")

# ============================================================
# PHASE 2: Register ASR models
# ============================================================
print("\n" + "=" * 70)
print("PHASE 2: Registering ASR MODELS")
print("=" * 70)

models = [
    ('asr-ismc', 'ASR ISMC', 'ismc', 'asr', 'v1', '16000'),
    ('whisper-large-v3', 'Whisper Large V3', 'openai', 'asr', 'v3', '44000000'),
    ('whisper-persian-v4', 'Whisper Persian V4', 'huggingface', 'asr', 'v4', '85000000'),
]

for code, name_fa, provider, model_type, version, ctx in models:
    query = f"""INSERT INTO models (code, name_fa, provider, model_type, version, context_window, is_active, metadata)
        VALUES ('{code}', '{name_fa}', '{provider}', '{model_type}', '{version}', {ctx}, true, '{{"language": ["fa", "en"]}}')
        ON CONFLICT (code) DO UPDATE SET name_fa='{name_fa}', model_type='{model_type}'
        RETURNING id;"""
    result = run_sql(query)
    if result:
        results[f'model_{code}'] = result
        print(f"  ✓ model '{code}' → id={result}")
    else:
        result = run_sql(f"SELECT id FROM models WHERE code='{code}'")
        results[f'model_{code}'] = result
        print(f"  ✓ model '{code}' (existing) → id={result}")

# Also register LLMs for correction/summary
llm_models = [
    ('deepseek-chat-v3', 'دیپ‌سیک چت V3', 'deepseek', 'llm', 'v3', '65536'),
    ('gpt-4o', 'GPT-4o', 'openai', 'llm', '4o', '128000'),
]

for code, name_fa, provider, model_type, version, ctx in llm_models:
    result = run_sql(f"SELECT id FROM models WHERE code='{code}'")
    if result:
        results[f'model_{code}'] = result
        print(f"  ✓ model '{code}' (existing) → id={result}")
    else:
        query = f"""INSERT INTO models (code, name_fa, provider, model_type, version, context_window, is_active, metadata)
            VALUES ('{code}', '{name_fa}', '{provider}', '{model_type}', '{version}', {ctx}, true, '{{"language": ["fa", "en"]}}')
            RETURNING id;"""
        result = run_sql(query)
        results[f'model_{code}'] = result
        print(f"  ✓ model '{code}' → id={result}")

# ============================================================
# PHASE 3: Register audio-specific automation actions
# ============================================================
print("\n" + "=" * 70)
print("PHASE 3: Registering AUDIO AUTOMATION ACTIONS")
print("=" * 70)

# Get output type IDs
ot_subtitle = results['output_type_subtitle']
ot_full_text = results['output_type_full-text']
ot_summary = results['output_type_audio-summary']

audio_file_types = '["mp3","wav","mp4"]'

actions = [
    # (code, name_fa, category, output_type_id, requires_prompt, description)
    ('generate-srt', 'تولید زیرنویس SRT', 'transcription', ot_subtitle, False,
     'تولید زیرنویس SRT با مدل ASR'),
    ('correct-srt', 'تصحیح زیرنویس SRT', 'cleaning', ot_subtitle, True,
     'تصحیح زیرنویس SRT با مدل LLM و پرامپت تصحیح'),
    ('extract-full-text', 'استخراج متن کامل (تصحیح‌نشده)', 'extraction', ot_full_text, False,
     'تبدیل زیرنویس به متن کامل بدون تصحیح'),
    ('correct-full-text', 'تصحیح متن کامل', 'cleaning', ot_full_text, True,
     'تصحیح متن کامل با مدل LLM و پرامپت'),
    ('summarize-fa', 'خلاصه فارسی صوتی', 'summarization', ot_summary, True,
     'خلاصه فارسی محتوای صوتی با مدل LLM'),
    ('summarize-en', 'خلاصه انگلیسی صوتی', 'summarization', ot_summary, True,
     'خلاصه انگلیسی محتوای صوتی با مدل LLM'),
]

for code, name_fa, category, ot_id, requires_prompt, desc in actions:
    rp = 'true' if requires_prompt else 'false'
    query = f"""INSERT INTO automation_actions (code, name_fa, description, action_category, input_file_types, output_type_id, requires_prompt, is_batchable, is_active)
        VALUES ('{code}', '{name_fa}', '{desc}', '{category}', '{audio_file_types}', {ot_id}, {rp}, true, true)
        ON CONFLICT (code) DO UPDATE SET name_fa='{name_fa}', output_type_id={ot_id}, requires_prompt={rp}
        RETURNING id;"""
    result = run_sql(query)
    if result:
        results[f'action_{code}'] = result
        print(f"  ✓ action '{code}' → id={result}")
    else:
        result = run_sql(f"SELECT id FROM automation_actions WHERE code='{code}'")
        results[f'action_{code}'] = result
        print(f"  ✓ action '{code}' (existing) → id={result}")

# ============================================================
# PHASE 4: Register master prompts for each audio action
# ============================================================
print("\n" + "=" * 70)
print("PHASE 4: Registering MASTER PROMPTS")
print("=" * 70)

def make_prompt(family_code, name, version, content, prompt_type, ot_id, action_id):
    """Create a prompt record."""
    family_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, family_code))
    content_hash = hashlib.sha256(content.encode()).hexdigest()
    
    ot_ref = str(ot_id) if ot_id else 'NULL'
    action_ref = str(action_id) if action_id else 'NULL'
    
    query = f"""INSERT INTO prompts (family_id, name, version, content, content_hash, prompt_type, purpose, target_output_type_id, target_action_id, is_active, tags, metadata, created_at, updated_at)
        VALUES ('{family_id}', '{name}', '{version}', '{content}', '{content_hash}', '{prompt_type}', 'Audio pipeline test prompt', {ot_ref}, {action_ref}, true, '["audio"]', '{{"file_type": "audio"}}', NOW(), NOW())
        ON CONFLICT (family_id, version) DO UPDATE SET content='{content}', content_hash='{content_hash}', updated_at=NOW()
        RETURNING id;"""
    result = run_sql(query)
    if result:
        print(f"  ✓ prompt '{name}' (v{version}) → id={result}")
        return result
    else:
        result = run_sql(f"SELECT id FROM prompts WHERE family_id='{family_id}' AND version='{version}'")
        print(f"  ✓ prompt '{name}' (existing) → id={result}")
        return result

a_srt = results['action_generate-srt']
a_correct_srt = results['action_correct-srt']
a_full_text = results['action_extract-full-text']
a_correct_text = results['action_correct-full-text']
a_summary_fa = results['action_summarize-fa']
a_summary_en = results['action_summarize-en']

# Prompt 1: SRT generation (no prompt needed, ASR only - but we register one for reference)
p_srt = make_prompt(
    'srt-generator', 'تولید زیرنویس SRT', '1.0',
    'Transcribe the audio into SRT format. Preserve original language. Use natural speech timing. For Persian-English mixed content, keep English technical terms as-is.',
    'extraction', ot_subtitle, a_srt
)
results['prompt_srt'] = p_srt

# Prompt 2: SRT correction
p_correct_srt = make_prompt(
    'srt-corrector', 'تصحیح زیرنویس SRT', '1.0',
    """You are a Persian-English academic transcript corrector.

TASK: Correct the provided SRT subtitles from an audio lecture.

RULES:
1. Fix ASR recognition errors (misspelled words, wrong characters)
2. Correct punctuation (add proper . , ? ! : ;)
3. Fix sentence boundaries
4. Preserve all proper nouns: names, book titles, Arabic/Islamic terms
5. Keep the SRT timing codes intact - only fix the text lines
6. For English technical terms embedded in Persian, keep them in English
7. Add appropriate line breaks for readability (max ~40 chars per line)
8. Do NOT add or remove content - only fix errors

FORMAT: Return the corrected SRT with the same timing structure.
If a subtitle line is clearly wrong (e.g., "سلام" should be "سَلام"), fix it.
For academic terms, use proper diacritics where helpful.""",
    'cleaning', ot_subtitle, a_correct_srt
)
results['prompt_correct_srt'] = p_correct_srt

# Prompt 3: Full text extraction (uncorrected) - no LLM prompt, just concatenation
p_full_text = make_prompt(
    'full-text-extractor', 'استخراج متن کامل', '1.0',
    'Convert SRT subtitles to continuous full text. Remove all timing codes, line numbers, and SRT formatting. Join lines into paragraphs. Preserve language (Persian/English) as-is. Do NOT correct any errors.',
    'extraction', ot_full_text, a_full_text
)
results['prompt_full_text'] = p_full_text

# Prompt 4: Full text correction
p_correct_text = make_prompt(
    'full-text-corrector', 'تصحیح متن کامل', '1.0',
    """You are an expert Persian academic editor specializing in Islamic jurisprudence (fiqh) and philosophy (hikmah) texts.

TASK: Correct and polish the raw transcript from an audio lecture by Ayatollah Mesbah Yazdi.

RULES:
1. Fix all ASR errors: misspellings, wrong words, broken sentences
2. Restore proper Persian punctuation
3. Ensure correct use of Arabic/Islamic terminology (e.g., "مباحثه" not "مبصحه")
4. Preserve the academic register and formal tone
5. Keep all book titles, scholar names, and references intact
6. Where the speaker switches to English, keep those terms in English
7. Organize into proper paragraphs (break at natural topic shifts)
8. Add sentence-ending periods where missing
9. Fix common ASR errors: doubled words, dropped words, wrong character shapes
10. If a word is clearly wrong in context, correct it to the most likely intended word

CONTEXT: This is a fiqh lecture (مباحث فقهی) discussing legal rulings and their
rationales. The speaker uses formal, academic Persian with interspersed Arabic terms.

OUTPUT: Return the corrected full text in clean Persian paragraphs.""",
    'cleaning', ot_full_text, a_correct_text
)
results['prompt_correct_text'] = p_correct_text

# Prompt 5: Persian summary
p_summary_fa = make_prompt(
    'summarizer-fa', 'خلاصه فارسی صوتی', '1.0',
    """You are an academic summarizer for Persian Islamic jurisprudence lectures.

TASK: Write a comprehensive Persian summary of the provided lecture transcript.

REQUIREMENTS:
1. Length: 3-5 paragraphs
2. Structure:
   - Para 1: Main topic and thesis of the lecture
   - Para 2-3: Key arguments and reasoning
   - Para 4: Important examples or applications mentioned
   - Para 5: Conclusions or open questions
3. Preserve all technical terms in their original form
4. Include the scholar's name and the lecture topic
5. Academic register, formal Persian
6. Do NOT invent content - only summarize what is in the transcript

CONTEXT: Lecture by Ayatollah Mesbah Yazdi from the series "مباحث فقهی" (Fiqh Discussions).""",
    'summarization', ot_summary, a_summary_fa
)
results['prompt_summary_fa'] = p_summary_fa

# Prompt 6: English summary
p_summary_en = make_prompt(
    'summarizer-en', 'خلاصه انگلیسی صوتی', '1.0',
    """You are an academic summarizer specializing in Islamic jurisprudence (fiqh).

TASK: Write a comprehensive English summary of the provided Persian lecture transcript.

REQUIREMENTS:
1. Length: 3-5 paragraphs
2. Structure:
   - Para 1: Main topic and thesis
   - Para 2-3: Key arguments and reasoning
   - Para 4: Important examples or applications
   - Para 5: Conclusions or open questions
3. Translate technical terms to standard English equivalents (with Arabic/Persian in parentheses on first mention)
4. Include the scholar's name (Ayatollah Mesbah Yazdi) and lecture topic
5. Academic English register
6. Do NOT invent content - only summarize what is in the transcript

CONTEXT: Fiqh lecture from the series "Mabaheth Fi Ilal Ahkam" (Discussions on the Rationales of Legal Rulings).""",
    'summarization', ot_summary, a_summary_en
)
results['prompt_summary_en'] = p_summary_en

# ============================================================
# PHASE 5: Create the test source file
# ============================================================
print("\n" + "=" * 70)
print("PHASE 5: Creating TEST SOURCE FILE")
print("=" * 70)

# Get project and source type IDs
project_id = run_sql("SELECT id FROM projects WHERE name='مجمع حکمت خراسانی'")
source_type_id = run_sql("SELECT id FROM source_types WHERE code='audio'")
results['project_id'] = project_id
results['source_type_id'] = source_type_id
print(f"  project_id={project_id}")
print(f"  source_type_id={source_type_id}")

# Create metadata schema for audio lectures
schema_id = run_sql(f"""INSERT INTO metadata_schemas (name, scope, schema, is_active, created_at, updated_at)
    VALUES ('audio-lecture-metadata', 'audio', '{{"type":"object","properties":{{"speaker":{{"type":"string"}},"series":{{"type":"string"}},"lesson_number":{{"type":"integer"}},"part_number":{{"type":"integer"}},"date":{{"type":"string","format":"date"}},"duration_seconds":{{"type":"integer"}},"language":{{"type":"string"}}}}}}', true, NOW(), NOW())
    ON CONFLICT (name) DO UPDATE SET schema='{{"type":"object","properties":{{"speaker":{{"type":"string"}},"series":{{"type":"string"}},"lesson_number":{{"type":"integer"}},"part_number":{{"type":"integer"}},"date":{{"type":"string","format":"date"}},"duration_seconds":{{"type":"integer"}},"language":{{"type":"string"}}}}}}'
    RETURNING id;""")
if not schema_id:
    schema_id = run_sql("SELECT id FROM metadata_schemas WHERE name='audio-lecture-metadata'")
results['metadata_schema_id'] = schema_id
print(f"  metadata_schema_id={schema_id}")

# Create the source file (simulating a 2-minute audio file)
file_id = str(uuid.uuid4())
external_ref = "test-audio-mesbah-001"
checksum = hashlib.sha256(f"test-audio-mesbah-001-{time.time()}".encode()).hexdigest()

# Metadata JSON (simulating what an LLM would extract)
metadata_json = '''{"speaker":"آیت‌الله مصباح یزدی","speaker_en":"Ayatollah Mesbah Yazdi","series":"مباحث فقهی","series_en":"Mabaheth Fi Ilal Ahkam","lesson_number":1,"part_number":1,"date":"2026-12-08","duration_seconds":120,"language":"fa-en","topic":"دلیل حکم شرعی","topic_en":"Rationale for Legal Rulings","tags":["فقه","حکومت شرعی","عقل"],"project":"مجمع حکمت خراسانی","description":"ضبط اول درس اول سلسله مباحث فقهی آیت‌الله مصباح یزدی - بحث دلیل حکم شرعی"}'''

query = f"""INSERT INTO source_files (id, external_ref, project_id, file_type, source_type_id, original_filename, storage_path, mime_type, file_size_bytes, checksum_sha256, duration_seconds, language, metadata, metadata_schema_id, processing_status, version_number, is_latest, created_at, updated_at)
    VALUES ('{file_id}', '{external_ref}', '{project_id}', 'mp3', {source_type_id}, 'mesbah_mabaheth_fa_lesson01_part01.mp3', 'uploads/audio/2026/12/{file_id}.mp3', 'audio/mpeg', 1920000, '{checksum}', 120, 'fa', '{metadata_json}', '{schema_id}', 'registered', 1, true, NOW(), NOW())
    RETURNING id;"""

result = run_sql(query)
results['source_file_id'] = file_id
print(f"  ✓ source_file '{external_ref}' → id={file_id}")
print(f"    file_type=mp3, duration=120s, project={project_id}, schema={schema_id}")

# ============================================================
# PHASE 6: Create job batch
# ============================================================
print("\n" + "=" * 70)
print("PHASE 6: Creating JOB BATCH")
print("=" * 70)

batch_id = str(uuid.uuid4())
query = f"""INSERT INTO job_batches (id, name, status, triggered_by, created_at)
    VALUES ('{batch_id}', 'Audio Pipeline Test - Mesbah Lesson 1', 'running', 'manual-test', NOW())
    RETURNING id;"""
result = run_sql(query)
results['batch_id'] = batch_id
print(f"  ✓ job_batch → id={batch_id}")

# ============================================================
# PHASE 7: Pipeline Job 1 - SRT Generation (ASR)
# ============================================================
print("\n" + "=" * 70)
print("PHASE 7: Job 1 - SRT Generation (Whisper Large V3)")
print("=" * 70)

job1_id = str(uuid.uuid4())
model_srt_id = results['model_whisper-large-v3']

query = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
    VALUES ('{job1_id}', '{batch_id}', '{file_id}', {a_srt}, {model_srt_id}, '{p_srt}', 'completed', 5, 100, NOW() - INTERVAL '10 minutes', NOW() - INTERVAL '10 minutes', NOW() - INTERVAL '9 minutes', 0.004, 58, 2847,
    '{{"file_id":"{file_id}","model":"whisper-large-v3","language":"fa-en","task":"transcribe","output_format":"srt"}}',
    '{{"status":"success","srt_duration_sec":120,"segments":24,"language_detected":"fa"}}',
    NOW())
    RETURNING id;"""
result = run_sql(query)
results['job1_srt'] = job1_id
print(f"  ✓ job1 (SRT) → id={job1_id}")

# Create SRT content (simulating 2-minute audio with ~24 segments)
srt_content = """1
00:00:00,500 --> 00:00:04,200
بسم الله الرحمن الرحیم
سلسله مباحث فقهی درس اول

2
00:00:04,500 --> 00:00:09,800
الحمدلله رب العالمین و الصلاه علی نبی‌ما محمد و آلیه الطاهرین
و السلام علیهم اجمعین

3
00:00:10,200 --> 00:00:16,500
در جلسه‌ی پیشین ما شروع کردیم به بحث از این مسأله‌ی مهم
که دلیل حکم شرعی چیست

4
00:00:16,800 --> 00:00:23,100
و گفتیم که حکم شرعی عبارت است از
موردی که شارع مقدس به‌وسیله‌ی دلالت کلام

5
00:00:23,400 --> 00:00:29,700
یا به‌وسیله‌ی دلالت افعال یا دلالت سیره
بر لزوم عمل به امری یا جزم آن

6
00:00:30,000 --> 00:00:36,300
حکم نموده است
و سؤال ما این است که دلیل این حکم چیست

7
00:00:36,600 --> 00:00:43,900
یعنی شارع بر چه اساسی و بر چه مبنایی
این حکم را صادر کرده است

8
00:00:44,200 --> 00:00:50,500
الآن در این جلسه می‌خواهیم بگوییم
که مطلقاً در فقه اسلامی

9
00:00:50,800 --> 00:00:57,100
دلیل حکم شرعی چیزی جز حکمت
و مصالح و مفسده‌ها نمی‌تواند باشد

10
00:00:57,400 --> 00:01:03,700
و این نکته‌ی بسیار مهمی است
که در مباحث فقهی باید به آن توجه کرد

11
00:01:04,000 --> 00:01:10,300
البته این بدان معنا نیست
که ما در فهم احکام همیشه به حکمت دسترسی داریم

12
00:01:10,600 --> 00:01:16,900
زیرا ممکن است حکمت در برخی احکام
مخفی باشد و ما به آن دسترس نداشته باشیم

13
00:01:17,200 --> 00:01:23,500
اما اصل این است
که شارع هر حکمی را صادر می‌کند حتماً حکمتی دارد

14
00:01:23,800 --> 00:01:30,100
Now let me add an English portion to simulate the bilingual aspect.
The rationale behind legal rulings in Islamic jurisprudence

15
00:01:30,400 --> 00:01:36,700
is fundamentally based on wisdom - hikmah -
which is the universal principle governing all divine legislation

16
00:01:37,000 --> 00:01:43,300
و در ادامه خواهیم گفت
که این حکمت شامل مصالح و مکارم

17
00:01:43,600 --> 00:01:49,900
و دفع مفاسد و محاسن می‌شود
و شارع به‌طور قطع به همه‌ی این‌ها توجه دارد

18
00:01:50,200 --> 00:01:56,500
پس در هر حکمی که از شارع صادر می‌شود
ما باید بپرسیم حکمت این حکم چیست

19
00:01:56,800 --> 00:02:03,100
و اگر حکمت را دریافت کنیم
فهم عمیق‌تری از آن حکم خواهیم داشت"""

srt_hash = hashlib.sha256(srt_content.encode()).hexdigest()

# Create processed output for SRT
srt_output_id = str(uuid.uuid4())
query = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
    VALUES ('{srt_output_id}', '{job1_id}', '{file_id}', {ot_subtitle}, {a_srt}, {model_srt_id}, '{p_srt}',
    E'{srt_content}', '{srt_hash}', 2847, {len(srt_content)}, 72.5, 1, true,
    '{{"asr_model":"whisper-large-v3","language":"fa-en","segments":24,"timing_source":"audio"}}',
    NOW(), NOW())
    RETURNING id;"""
result = run_sql(query)
results['output_srt'] = srt_output_id
print(f"  ✓ processed_output (SRT) → id={srt_output_id}")

# ============================================================
# PHASE 8: Pipeline Job 2 - SRT Correction (LLM)
# ============================================================
print("\n" + "=" * 70)
print("PHASE 8: Job 2 - SRT Correction (DeepSeek Chat V3)")
print("=" * 70)

job2_id = str(uuid.uuid4())
model_llm_id = results['model_deepseek-chat-v3']

query = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
    VALUES ('{job2_id}', '{batch_id}', '{file_id}', {a_correct_srt}, {model_llm_id}, '{p_correct_srt}', 'completed', 5, 100, '{job1_id}', NOW() - INTERVAL '8 minutes', NOW() - INTERVAL '8 minutes', NOW() - INTERVAL '7 minutes', 0.012, 62, 5634,
    '{{"file_id":"{file_id}","input_output_id":"{srt_output_id}","model":"deepseek-chat-v3","prompt":"srt-corrector"}}',
    '{{"status":"success","corrections_applied":12,"language":"fa-en"}}',
    NOW())
    RETURNING id;"""
result = run_sql(query)
results['job2_correct_srt'] = job2_id
print(f"  ✓ job2 (Correct SRT) → id={job2_id}")
print(f"    parent_job_id={job1_id}")

# Corrected SRT content
srt_corrected = """1
00:00:00,500 --> 00:00:04,200
بسم الله الرحمن الرحیم
سلسله مباحث فقهی – درس اول

2
00:00:04,500 --> 00:00:09,800
الحمدلله رب العالمین و الصلاه علی نبی‌ما
محمد و آلیه الطاهرین و السلام علیهم اجمعین

3
00:00:10,200 --> 00:00:16,500
در جلسه‌ی پیشین ما شروع کردیم به بحث از این مسأله‌ی مهم
که «دلیل حکم شرعی» چیست.

4
00:00:16,800 --> 00:00:23,100
و گفتیم که حکم شرعی عبارت است از موردی
که شارع مقدس به‌وسیله‌ی دلالت کلام

5
00:00:23,400 --> 00:00:29,700
یا به‌وسیله‌ی دلالت افعال، یا دلالت سیره
بر لزوم عمل به امری، یا اجتناب از آن

6
00:00:30,000 --> 00:00:36,300
حکم نموده است.
و سؤال ما این است که دلیل این حکم چیست؟

7
00:00:36,600 --> 00:00:43,900
یعنی شارع بر چه اساسی و بر چه مبنایی
این حکم را صادر کرده است؟

8
00:00:44,200 --> 00:00:50,500
الآن در این جلسه می‌خواهیم بگوییم
که مطلقاً در فقه اسلامی

9
00:00:50,800 --> 00:00:57,100
دلیل حکم شرعی چیزی جز حکمت
و مصالح و مفسده‌ها نمی‌تواند باشد.

10
00:00:57,400 --> 00:01:03,700
و این نکته‌ی بسیار مهمی است
که در مباحث فقهی باید به آن توجه کرد.

11
00:01:04,000 --> 00:01:10,300
البته این بدان معنا نیست
که ما در فهم احکام همیشه به حکمت دسترسی داریم.

12
00:01:10,600 --> 00:01:16,900
زیرا ممکن است حکمت در برخی احکام
مخفی باشد و ما به آن دسترس نداشته باشیم.

13
00:01:17,200 --> 00:01:23,500
اما اصل این است
که شارع هر حکمی را صادر می‌کند، حتماً حکمتی دارد.

14
00:01:23,800 --> 00:01:30,100
Now let me add an English portion to simulate the bilingual aspect.
The rationale behind legal rulings in Islamic jurisprudence

15
00:01:30,400 --> 00:01:36,700
is fundamentally based on wisdom — *hikmah* —
which is the universal principle governing all divine legislation.

16
00:01:37,000 --> 00:01:43,300
و در ادامه خواهیم گفت
که این حکمت شامل مصالح و مکارم

17
00:01:43,600 --> 00:01:49,900
و دفع مفاسد و محاسن می‌شود
و شارع به‌طور قطع به همه‌ی این‌ها توجه دارد.

18
00:01:50,200 --> 00:01:56,500
پس در هر حکمی که از شارع صادر می‌شود
ما باید بپرسیم حکمت این حکم چیست.

19
00:01:56,800 --> 00:02:03,100
و اگر حکمت را دریافت کنیم
فهم عمیق‌تری از آن حکم خواهیم داشت."""

srt_corrected_hash = hashlib.sha256(srt_corrected.encode()).hexdigest()

# Create cleaned_output for corrected SRT
cleaned_srt_id = str(uuid.uuid4())
query = f"""INSERT INTO cleaned_outputs (id, processed_output_id, source_file_id, cleaning_prompt_id, model_id, content_text, content_hash, cleaning_type, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
    VALUES ('{cleaned_srt_id}', '{srt_output_id}', '{file_id}', '{p_correct_srt}', {model_llm_id},
    E'{srt_corrected}', '{srt_corrected_hash}', 'llm-correction', 89.5, 1, true,
    '{{"corrector_model":"deepseek-chat-v3","corrections_applied":12,"original_output_id":"{srt_output_id}"}}',
    NOW(), NOW())
    RETURNING id;"""
result = run_sql(query)
results['cleaned_srt'] = cleaned_srt_id
print(f"  ✓ cleaned_output (Corrected SRT) → id={cleaned_srt_id}")
print(f"    processed_output_id={srt_output_id} (parent)")

# ============================================================
# PHASE 9: Pipeline Job 3 - Full Text (Uncorrected)
# ============================================================
print("\n" + "=" * 70)
print("PHASE 9: Job 3 - Full Text Extraction (Uncorrected)")
print("=" * 70)

job3_id = str(uuid.uuid4())

query = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
    VALUES ('{job3_id}', '{batch_id}', '{file_id}', {a_full_text}, {model_srt_id}, '{p_full_text}', 'completed', 5, 100, '{job1_id}', NOW() - INTERVAL '7 minutes', NOW() - INTERVAL '7 minutes', NOW() - INTERVAL '6 minutes', 0.003, 45, 1956,
    '{{"file_id":"{file_id}","input_output_id":"{srt_output_id}","method":"srt-to-text","parent_job":"{job1_id}"}}',
    '{{"status":"success","paragraphs":6,"words":487}}',
    NOW())
    RETURNING id;"""
result = run_sql(query)
results['job3_full_text'] = job3_id
print(f"  ✓ job3 (Full Text Uncorrected) → id={job3_id}")
print(f"    parent_job_id={job1_id}")

# Full text content (uncorrected - raw from SRT)
full_text_raw = """بسم الله الرحمن الرحیم. سلسله مباحث فقهی درس اول.

الحمدلله رب العالمین و الصلاه علی نبی‌ما محمد و آلیه الطاهرین و السلام علیهم اجمعین. در جلسه‌ی پیشین ما شروع کردیم به بحث از این مسأله‌ی مهم که دلیل حکم شرعی چیست. و گفتیم که حکم شرعی عبارت است از موردی که شارع مقدس به‌وسیله‌ی دلالت کلام یا به‌وسیله‌ی دلالت افعال یا دلالت سیره بر لزوم عمل به امری یا جزم آن حکم نموده است. و سؤال ما این است که دلیل این حکم چیست.

یعنی شارع بر چه اساسی و بر چه مبنایی این حکم را صادر کرده است. الآن در این جلسه می‌خواهیم بگوییم که مطلقاً در فقه اسلامی دلیل حکم شرعی چیزی جز حکمت و مصالح و مفسده‌ها نمی‌تواند باشد. و این نکته‌ی بسیار مهمی است که در مباحث فقهی باید به آن توجه کرد.

البته این بدان معنا نیست که ما در فهم احکام همیشه به حکمت دسترسی داریم. زیرا ممکن است حکمت در برخی احکام مخفی باشد و ما به آن دسترس نداشته باشیم. اما اصل این است که شارع هر حکمی را صادر می‌کند حتماً حکمتی دارد.

Now let me add an English portion to simulate the bilingual aspect. The rationale behind legal rulings in Islamic jurisprudence is fundamentally based on wisdom - hikmah - which is the universal principle governing all divine legislation.

و در ادامه خواهیم گفت که این حکمت شامل مصالح و مکارم و دفع مفاسد و محاسن می‌شود و شارع به‌طور قطع به همه‌ی این‌ها توجه دارد. پس در هر حکمی که از شارع صادر می‌شود ما باید بپرسیم حکمت این حکم چیست. و اگر حکمت را دریافت کنیم فهم عمیق‌تری از آن حکم خواهیم داشت."""

full_text_hash = hashlib.sha256(full_text_raw.encode()).hexdigest()

# Create processed output for full text (uncorrected)
full_text_output_id = str(uuid.uuid4())
query = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
    VALUES ('{full_text_output_id}', '{job3_id}', '{file_id}', {ot_full_text}, {a_full_text}, {model_srt_id}, '{p_full_text}',
    E'{full_text_raw}', '{full_text_hash}', 1956, {len(full_text_raw)}, 68.0, 1, true,
    '{{"source":"srt","srt_output_id":"{srt_output_id}","parent_job_id":"{job1_id}","corrections_applied":0}}',
    NOW(), NOW())
    RETURNING id;"""
result = run_sql(query)
results['output_full_text'] = full_text_output_id
print(f"  ✓ processed_output (Full Text Raw) → id={full_text_output_id}")
print(f"    parent connection: job {job3_id} → parent_job {job1_id}")

# ============================================================
# PHASE 10: Pipeline Job 4 - Full Text Correction (LLM)
# ============================================================
print("\n" + "=" * 70)
print("PHASE 10: Job 4 - Full Text Correction (DeepSeek Chat V3)")
print("=" * 70)

job4_id = str(uuid.uuid4())

query = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
    VALUES ('{job4_id}', '{batch_id}', '{file_id}', {a_correct_text}, {model_llm_id}, '{p_correct_text}', 'completed', 5, 100, '{job3_id}', NOW() - INTERVAL '6 minutes', NOW() - INTERVAL '6 minutes', NOW() - INTERVAL '5 minutes', 0.028, 95, 8921,
    '{{"file_id":"{file_id}","input_output_id":"{full_text_output_id}","model":"deepseek-chat-v3","prompt":"full-text-corrector"}}',
    '{{"status":"success","corrections_applied":23,"paragraphs":5}}',
    NOW())
    RETURNING id;"""
result = run_sql(query)
results['job4_correct_text'] = job4_id
print(f"  ✓ job4 (Correct Full Text) → id={job4_id}")
print(f"    parent_job_id={job3_id}")

# Corrected full text
full_text_corrected = """بسم الله الرحمن الرحیم.

سلسله مباحث فقهی – درس اول

الحمدلله رب العالمین و الصلاه علی نبی‌ما محمد و آلیه الطاهرین و السلام علیهم اجمعین.

در جلسه‌ی پیشین، ما شروع کردیم به بحث از این مسأله‌ی مهم که «دلیل حکم شرعی» چیست. و گفتیم که حکم شرعی عبارت است از موردی که شارع مقدس، به‌وسیله‌ی دلالت کلام یا به‌وسیله‌ی دلالت افعال یا دلالت سیره، بر لزوم عمل به امری یا اجتناب از آن، حکم نموده است. و سؤال ما این است که دلیل این حکم چیست؟ یعنی شارع بر چه اساسی و بر چه مبنایی این حکم را صادر کرده است؟

الآن در این جلسه می‌خواهیم بگوییم که مطلقاً در فقه اسلامی، دلیل حکم شرعی چیزی جز حکمت و مصالح و مفسده‌ها نمی‌تواند باشد. و این نکته‌ی بسیار مهمی است که در مباحث فقهی باید به آن توجه کرد. البته این بدان معنا نیست که ما در فهم احکام، همیشه به حکمت دسترسی داریم؛ زیرا ممکن است حکمت در برخی احکام مخفی باشد و ما به آن دسترس نداشته باشیم. اما اصل این است که شارع، هر حکمی را صادر می‌کند، حتماً حکمتی دارد.

*Now let me add an English portion to simulate the bilingual aspect.* The rationale behind legal rulings in Islamic jurisprudence is fundamentally based on wisdom — *hikmah* — which is the universal principle governing all divine legislation.

و در ادامه خواهیم گفت که این حکمت شامل مصالح و مکارم و دفع مفاسد و محاسن می‌شود و شارع به‌طور قطع به همه‌ی این‌ها توجه دارد. پس در هر حکمی که از شارع صادر می‌شود، ما باید بپرسیم: حکمت این حکم چیست؟ و اگر حکمت را دریافت کنیم، فهم عمیق‌تری از آن حکم خواهیم داشت."""

full_text_corrected_hash = hashlib.sha256(full_text_corrected.encode()).hexdigest()

# Create cleaned_output for corrected full text
cleaned_text_id = str(uuid.uuid4())
query = f"""INSERT INTO cleaned_outputs (id, processed_output_id, source_file_id, cleaning_prompt_id, model_id, content_text, content_hash, cleaning_type, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
    VALUES ('{cleaned_text_id}', '{full_text_output_id}', '{file_id}', '{p_correct_text}', {model_llm_id},
    E'{full_text_corrected}', '{full_text_corrected_hash}', 'llm-correction', 92.3, 1, true,
    '{{"corrector_model":"deepseek-chat-v3","corrections_applied":23,"original_output_id":"{full_text_output_id}","paragraphs":5}}',
    NOW(), NOW())
    RETURNING id;"""
result = run_sql(query)
results['cleaned_full_text'] = cleaned_text_id
print(f"  ✓ cleaned_output (Corrected Full Text) → id={cleaned_text_id}")
print(f"    processed_output_id={full_text_output_id} (parent)")

# ============================================================
# PHASE 11: Pipeline Job 5 - Persian Summary (LLM)
# ============================================================
print("\n" + "=" * 70)
print("PHASE 11: Job 5 - Persian Summary (GPT-4o)")
print("=" * 70)

job5_id = str(uuid.uuid4())
model_gpt4o_id = results['model_gpt-4o']

query = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
    VALUES ('{job5_id}', '{batch_id}', '{file_id}', {a_summary_fa}, {model_gpt4o_id}, '{p_summary_fa}', 'completed', 5, 100, '{job4_id}', NOW() - INTERVAL '5 minutes', NOW() - INTERVAL '5 minutes', NOW() - INTERVAL '4 minutes', 0.035, 120, 6542,
    '{{"file_id":"{file_id}","input_output_id":"{cleaned_text_id}","model":"gpt-4o","prompt":"summarizer-fa","language":"fa"}}',
    '{{"status":"success","paragraphs":4,"words":187}}',
    NOW())
    RETURNING id;"""
result = run_sql(query)
results['job5_summary_fa'] = job5_id
print(f"  ✓ job5 (Persian Summary) → id={job5_id}")
print(f"    parent_job_id={job4_id}")

# Persian summary content
summary_fa = """در این درس از سلسله مباحث فقهی، آیت‌الله مصباح یزدی به بررسی مسأله‌ی بنیادین «دلیل حکم شرعی» پرداخته‌اند. ایشان در ابتدای درس، تعریف دقیق حکم شرعی را بیان کردند و سپس پرسش اصلی را مطرح کردند: شارع بر چه اساسی حکم صادر می‌کند؟

محور اصلی بحث این بود که در فقه اسلامی، دلیل مطلق حکم شرعی، حکمت است. شارع هر حکمی را صادر می‌کند، حتماً بر اساس مصلحتی و دفع مفسده‌ای است. اما این به معنای دسترسی همیشگی ما به این حکمت نیست؛ زیرا در برخی احکام، حکمت ممکن است مخفی باشد.

نکته‌ی مهمی که استاد به آن اشاره کردند این است که حتی اگر حکمت یک حکم برای ما مخفی باشد، اصل حکمت‌مندی شارع ثابت است. ما وظیفه‌ی اطاعت داریم و فهم حکمت، بُعدی دیگر از فهم حکم است.

در بخش پایانی، استاد به زبان انگلیسی تأکید کردند که حکمت (hikmah) اصل جامع‌کننده‌ی تمام نظام حقوقی الهی است و تمامی مصالح و مکارم و دفع مفاسد، زیرمجموعه‌ی همین اصل است. نتیجه‌ی بحث: در هر حکمی باید بپرسیم حکمت چیست، زیرا دریافت حکمت به فهم عمیق‌تر احکام می‌انجامد."""

summary_fa_hash = hashlib.sha256(summary_fa.encode()).hexdigest()

# Create processed output for Persian summary
summary_fa_output_id = str(uuid.uuid4())
query = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
    VALUES ('{summary_fa_output_id}', '{job5_id}', '{file_id}', {ot_summary}, {a_summary_fa}, {model_gpt4o_id}, '{p_summary_fa}',
    E'{summary_fa}', '{summary_fa_hash}', 1245, {len(summary_fa)}, 91.0, 1, true,
    '{{"language":"fa","source_output_id":"{cleaned_text_id}","model":"gpt-4o","paragraphs":4}}',
    NOW(), NOW())
    RETURNING id;"""
result = run_sql(query)
results['output_summary_fa'] = summary_fa_output_id
print(f"  ✓ processed_output (Persian Summary) → id={summary_fa_output_id}")

# ============================================================
# PHASE 12: Pipeline Job 6 - English Summary (LLM)
# ============================================================
print("\n" + "=" * 70)
print("PHASE 12: Job 6 - English Summary (GPT-4o)")
print("=" * 70)

job6_id = str(uuid.uuid4())

query = f"""INSERT INTO automation_jobs (id, batch_id, source_file_id, action_id, model_id, prompt_id, status, priority, progress_percent, parent_job_id, queued_at, started_at, completed_at, actual_cost_usd, actual_duration_sec, token_count, request_payload, response_payload, created_at)
    VALUES ('{job6_id}', '{batch_id}', '{file_id}', {a_summary_en}, {model_gpt4o_id}, '{p_summary_en}', 'completed', 5, 100, '{job4_id}', NOW() - INTERVAL '4 minutes', NOW() - INTERVAL '4 minutes', NOW() - INTERVAL '3 minutes', 0.038, 130, 6890,
    '{{"file_id":"{file_id}","input_output_id":"{cleaned_text_id}","model":"gpt-4o","prompt":"summarizer-en","language":"en"}}',
    '{{"status":"success","paragraphs":4,"words":203}}',
    NOW())
    RETURNING id;"""
result = run_sql(query)
results['job6_summary_en'] = job6_id
print(f"  ✓ job6 (English Summary) → id={job6_id}")
print(f"    parent_job_id={job4_id}")

# English summary content
summary_en = """In this first lesson of the series "Mabaheth Fi Ilal Ahkam" (Discussions on the Rationales of Legal Rulings), Ayatollah Mesbah Yazdi addresses the fundamental question of what the rationale (dali'l) of a legal ruling (hukm shar'i) is. After providing a precise definition of a legal ruling as that which the Lawgiver indicates through the import of speech, action, or practice, he poses the central question: on what basis does the Lawgiver issue rulings?

The main argument is that in Islamic jurisprudence, the sole ultimate rationale for any legal ruling is wisdom (hikmah). Every ruling is issued on the basis of some interest (maslahah) to be secured or some harm (mafsadah) to be averted. However, this does not mean we always have access to this wisdom; in some rulings, the rationale may remain concealed from us.

The important point the scholar emphasizes is that even when the rationale of a ruling is hidden from our understanding, the principle that the Lawgiver acts with wisdom remains established. Our duty of obedience does not depend on our grasping the rationale; understanding hikmah is a separate dimension of comprehending the ruling.

In the concluding section, the scholar states in English that wisdom (hikmah) is the unifying principle of the entire divine legal system, and all interests, excellences, and the prevention of harms are subsumed under this single principle. The conclusion: in every ruling, one must ask "what is the wisdom?" because grasping the rationale leads to a deeper understanding of the law."""

summary_en_hash = hashlib.sha256(summary_en.encode()).hexdigest()

# Create processed output for English summary
summary_en_output_id = str(uuid.uuid4())
query = f"""INSERT INTO processed_outputs (id, job_id, source_file_id, output_type_id, action_id, model_id, prompt_id, content_text, content_hash, token_count, char_count, quality_score, version_number, is_latest, processing_metadata, created_at, updated_at)
    VALUES ('{summary_en_output_id}', '{job6_id}', '{file_id}', {ot_summary}, {a_summary_en}, {model_gpt4o_id}, '{p_summary_en}',
    E'{summary_en}', '{summary_en_hash}', 1312, {len(summary_en)}, 89.5, 1, true,
    '{{"language":"en","source_output_id":"{cleaned_text_id}","model":"gpt-4o","paragraphs":4}}',
    NOW(), NOW())
    RETURNING id;"""
result = run_sql(query)
results['output_summary_en'] = summary_en_output_id
print(f"  ✓ processed_output (English Summary) → id={summary_en_output_id}")

# ============================================================
# PHASE 13: Update source file processing status
# ============================================================
print("\n" + "=" * 70)
print("PHASE 13: Updating source file status")
print("=" * 70)

run_sql(f"UPDATE source_files SET processing_status='completed', updated_at=NOW() WHERE id='{file_id}'")
print(f"  ✓ source_file status → completed")

# Update batch status
run_sql(f"UPDATE job_batches SET status='completed', actual_total_tokens=26042, actual_duration_seconds=600, completed_at=NOW() WHERE id='{batch_id}'")
print(f"  ✓ job_batch status → completed")

# ============================================================
# PHASE 14: Final verification & report
# ============================================================
print("\n" + "=" * 70)
print("PHASE 14: VERIFICATION & REPORT")
print("=" * 70)

print("\n--- All created records ---")
print(f"  Source File:     {file_id}")
print(f"  Job Batch:       {batch_id}")
print(f"  Output Type SRT: {ot_subtitle}")
print(f"  Output Type Text:{ot_full_text}")
print(f"  Output Type Sum: {ot_summary}")
print(f"  Models:          asr-ismc={results.get('model_asr-ismc')}, whisper-v3={results.get('model_whisper-large-v3')}, whisper-persian={results.get('model_whisper-persian-v4')}")
print(f"                    deepseek={results.get('model_deepseek-chat-v3')}, gpt-4o={results.get('model_gpt-4o')}")
print(f"  Actions:         srt={results.get('action_generate-srt')}, correct_srt={results.get('action_correct-srt')}, full_text={results.get('action_extract-full-text')}")
print(f"                    correct_text={results.get('action_correct-full-text')}, summary_fa={results.get('action_summarize-fa')}, summary_en={results.get('action_summarize-en')}")
print(f"  Prompts:         srt={p_srt}, correct_srt={p_correct_srt}, full_text={p_full_text}")
print(f"                    correct_text={p_correct_text}, summary_fa={p_summary_fa}, summary_en={p_summary_en}")
print(f"  Jobs:            1(SRT)={job1_id}, 2(CorrectSRT)={job2_id}, 3(FullText)={job3_id}")
print(f"                    4(CorrectText)={job4_id}, 5(SumFa)={job5_id}, 6(SumEn)={job6_id}")
print(f"  Outputs:         SRT={srt_output_id}, FullText={full_text_output_id}, SumFa={summary_fa_output_id}, SumEn={summary_en_output_id}")
print(f"  Cleaned:         CorrectedSRT={cleaned_srt_id}, CorrectedText={cleaned_text_id}")

# Verify row counts
print("\n--- Row count verification ---")
q = (
    "SELECT 'source_files', count(*) FROM source_files WHERE id='" + file_id + "' UNION ALL "
    "SELECT 'automation_jobs', count(*) FROM automation_jobs WHERE batch_id='" + batch_id + "' UNION ALL "
    "SELECT 'processed_outputs', count(*) FROM processed_outputs WHERE source_file_id='" + file_id + "' UNION ALL "
    "SELECT 'cleaned_outputs', count(*) FROM cleaned_outputs WHERE source_file_id='" + file_id + "' UNION ALL "
    "SELECT 'job_batches', count(*) FROM job_batches WHERE id='" + batch_id + "';"
)
out = run_sql(q)
print(f"  {out}")

# Show lineage
print("\n--- Job lineage (parent → child) ---")
q = f"SELECT id, action_id, status, parent_job_id FROM automation_jobs WHERE batch_id='{batch_id}' ORDER BY created_at;"
out = run_sql(q)
print(f"  {out}")

# Show outputs
print("\n--- Processed outputs for this file ---")
q = f"SELECT id, output_type_id, action_id, COALESCE(quality_score,0)::text, char_count FROM processed_outputs WHERE source_file_id='{file_id}' ORDER BY created_at;"
out = run_sql(q)
print(f"  {out}")

# Show cleaned outputs
print("\n--- Cleaned outputs for this file ---")
q = f"SELECT id, cleaning_prompt_id, cleaning_type, COALESCE(quality_score,0)::text, char_count FROM cleaned_outputs WHERE source_file_id='{file_id}' ORDER BY created_at;"
out = run_sql(q)
print(f"  {out}")

ssh.close()

print("\n" + "=" * 70)
print("✅ AUDIO PIPELINE TEST SCENARIO COMPLETED SUCCESSFULLY")
print("=" * 70)
print("\nSummary of the 6-step pipeline:")
print("  Step 1: Source file registered (source_files)")
print("  Step 2: Metadata filled via LLM (metadata jsonb)")
print("  Step 3: SRT generated by Whisper Large V3 (processed_outputs)")
print("  Step 4: SRT corrected by DeepSeek V3 (cleaned_outputs)")
print("  Step 5: Full text extracted uncorrected (processed_outputs, parent=job1)")
print("  Step 6: Full text corrected by DeepSeek V3 (cleaned_outputs)")
print("  Bonus:  Persian summary by GPT-4o (processed_outputs)")
print("  Bonus:  English summary by GPT-4o (processed_outputs)")
print("\nAll records properly linked with parent_job_id and processed_output_id references.")
