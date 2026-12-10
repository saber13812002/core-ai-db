import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('172.30.0.133', port=22, username='saber', timeout=25, allow_agent=True, look_for_keys=True)

# Get all tables with row counts, column counts
cmds = [
    # All tables with row counts
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT t.relname, c.col_count, t.n_live_tup,
           CASE WHEN v.viewname IS NOT NULL THEN 'VIEW' ELSE 'TABLE' END
    FROM pg_stat_user_tables t
    LEFT JOIN (SELECT c1.table_name, count(*) as col_count FROM information_schema.columns c1 GROUP BY 1) c ON c.table_name = t.relname
    LEFT JOIN pg_views v ON v.viewname = t.relname
    ORDER BY t.relname;
    \" """,
    # All views
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT viewname FROM pg_views WHERE schemaname='public' ORDER BY 1;
    \" """,
    # All indexes count
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT count(*) FROM pg_indexes WHERE schemaname='public';
    \" """,
    # Foreign keys
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT conrelid::regclass || ' -> ' || confrelid::regclass
    FROM pg_constraint WHERE contype='f' ORDER BY 1;
    \" """,
    # API keys
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT name, is_active, last_used_at, created_at FROM api_keys ORDER BY created_at;
    \" """,
    # Extensions
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT extname FROM pg_extension ORDER BY 1;
    \" """,
    # Disk usage
    """docker exec core-ai-db-staging-db-1 psql -U core_ai -d core_ai_db_staging -Atc "
    SELECT pg_size_pretty(pg_database_size('core_ai_db_staging'));
    \" """,
    # Container status
    "docker ps --format 'table {{.Names}}\\t{{.Status}}\\t{{.Ports}}' | grep core-ai",
    # Swagger check
    "curl -s -o /dev/null -w '%{http_code}' http://localhost:8161/",
    # API health
    "curl -s http://localhost:8160/health",
    # OpenAPI check
    "curl -s -o /dev/null -w '%{http_code}' http://localhost:8160/openapi.json",
]

for c in cmds:
    c = c.strip()
    stdin, stdout, stderr = ssh.exec_command(c, timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    label = c[:80].replace('\n', ' ')
    print(f'=== {label} ===')
    print(out if out else f'(empty)')
    if err:
        print(f'STDERR: {err[:200]}')
    print()

ssh.close()
