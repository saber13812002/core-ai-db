#!/usr/bin/env python3
"""Connect to 172.30.0.133 via SSH, docker exec into postgres, and dump all schemas."""
import paramiko
import sys
import os

HOST = "172.30.0.133"
USER = "saber"
KEY_PATH = r"C:\Users\s.tabatabaei\.ssh\id_ed25519"
OUTPUT_FILE = r"C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\storage\db_schema_dump.txt"

DB_USER = "core_ai"
DB_NAME = "core_ai_db_staging"
CONTAINER = "core-ai-db-staging-db-1"

SQL_QUERIES = {
    "DISTINCT_TABLES": (
        "SELECT DISTINCT table_name FROM information_schema.columns "
        "WHERE table_schema='public' ORDER BY table_name;"
    ),
    "TABLES_AND_COLUMNS": (
        "SELECT table_name, column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns "
        "WHERE table_schema='public' ORDER BY table_name, ordinal_position;"
    ),
    "FOREIGN_KEYS": (
        "SELECT tc.table_name, kcu.column_name, ccu.table_name AS foreign_table, "
        "ccu.column_name AS foreign_column "
        "FROM information_schema.table_constraints tc "
        "JOIN information_schema.key_column_usage kcu ON tc.constraint_name = kcu.constraint_name "
        "JOIN information_schema.constraint_column_usage ccu ON tc.constraint_name = ccu.constraint_name "
        "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema='public' "
        "ORDER BY tc.table_name, kcu.column_name;"
    ),
}


def run(ssh, cmd):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=120)
    exit_status = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    return exit_status, out, err


def build_psql_cmd(sql: str) -> str:
    """Build docker exec psql command. Use -t -A -F'|' for clean pipe-delimited output."""
    # We need to pass SQL to psql -c. Since the SQL contains single quotes
    # (in table_schema='public'), we need to be careful with shell quoting.
    # Strategy: use double quotes for the outer shell, and escape inner double quotes.
    # The SQL contains single quotes but no double quotes, so wrapping in double
    # quotes in the shell should work.
    # 
    # But docker exec passes args, so: docker exec <container> psql -U user -d db -t -A -F '|' -c "SQL"
    # The single quotes in SQL are fine inside double-quoted shell string.
    
    sql_escaped = sql.replace('"', '\\"')
    return (
        f"docker exec {CONTAINER} psql -U {DB_USER} -d {DB_NAME} "
        f"-t -A -F '|' "
        f"-c \"{sql_escaped}\""
    )


def main():
    key = paramiko.Ed25519Key.from_private_key_file(KEY_PATH)
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print(f"Connecting to {HOST} as {USER}...", file=sys.stderr)
    try:
        ssh.connect(HOST, username=USER, pkey=key, timeout=30)
        print("SSH connected.", file=sys.stderr)
    except Exception as e:
        print(f"SSH connection failed: {e}", file=sys.stderr)
        sys.exit(1)

    results = {}
    errors = []

    for name, sql in SQL_QUERIES.items():
        print(f"Running query: {name}...", file=sys.stderr)
        cmd = build_psql_cmd(sql)
        print(f"  CMD: {cmd}", file=sys.stderr)
        
        exit_status, out, err = run(ssh, cmd)
        
        if exit_status != 0:
            error_msg = f"ERROR (exit {exit_status}): {err.strip()}"
            print(f"  {error_msg}", file=sys.stderr)
            errors.append(f"{name}: {error_msg}")
            results[name] = error_msg
        else:
            line_count = len([l for l in out.strip().split('\n') if l.strip()])
            print(f"  OK: {line_count} rows", file=sys.stderr)
            results[name] = out

    ssh.close()
    print("SSH disconnected.", file=sys.stderr)

    if errors:
        print(f"\nWARNINGS: {len(errors)} queries failed", file=sys.stderr)

    # Write output to file
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("=" * 100 + "\n")
        f.write("DATABASE SCHEMA DUMP - core_ai_db_staging\n")
        f.write(f"Host: {HOST} | Container: {CONTAINER} | User: {DB_USER} | DB: {DB_NAME} | Schema: public\n")
        f.write(f"Dumped: 2026-12-09\n")
        f.write("=" * 100 + "\n\n")

        # Section 1: Table list
        f.write("=" * 100 + "\n")
        f.write("SECTION 1: ALL TABLES (distinct)\n")
        f.write("=" * 100 + "\n\n")
        f.write(results.get("DISTINCT_TABLES", "N/A"))
        f.write("\n\n")

        # Section 2: Columns
        f.write("=" * 100 + "\n")
        f.write("SECTION 2: ALL COLUMNS BY TABLE\n")
        f.write("Format: table_name | column_name | data_type | is_nullable | column_default\n")
        f.write("=" * 100 + "\n\n")
        f.write(results.get("TABLES_AND_COLUMNS", "N/A"))
        f.write("\n\n")

        # Section 3: Foreign keys
        f.write("=" * 100 + "\n")
        f.write("SECTION 3: ALL FOREIGN KEY RELATIONSHIPS\n")
        f.write("Format: table_name | column_name | foreign_table | foreign_column\n")
        f.write("=" * 100 + "\n\n")
        f.write(results.get("FOREIGN_KEYS", "N/A"))
        f.write("\n")

    # Print summary
    total_lines = sum(len(results.get(k, "").strip().split('\n')) for k in results if results.get(k, "").strip())
    print(f"\nSchema dump written to: {OUTPUT_FILE}", file=sys.stderr)
    print(f"Total data lines: {total_lines}", file=sys.stderr)
    print("Done!", file=sys.stderr)


if __name__ == "__main__":
    main()
