import os
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

PROJECT = Path(__file__).resolve().parent
BACKUPS = Path.home() / "document-backups"
load_dotenv(PROJECT / ".env")


def main():
    pg_dumps = sorted(Path(r"C:\Program Files\PostgreSQL").glob("*/bin/pg_dump.exe"))
    if not pg_dumps:
        raise SystemExit("Could not find pg_dump.exe. Is PostgreSQL installed?")

    BACKUPS.mkdir(exist_ok=True)
    target = BACKUPS / f"backup-{datetime.now():%Y-%m-%d-%H%M}.zip"

    with tempfile.TemporaryDirectory() as temp:
        database = Path(temp) / "database.sql"
        subprocess.run(
            [str(pg_dumps[-1]), "-h", "localhost", "-U", "postgres",
             "-f", str(database), "document_intelligence"],
            env={**os.environ, "PGPASSWORD": os.getenv("DB_PASSWORD", "")},
            check=True,
        )

        workflows = Path(temp) / "n8n_workflows.json"
        try:
            subprocess.run(
                ["n8n.cmd", "export:workflow", "--all", f"--output={workflows}"],
                check=True, timeout=180,
            )
        except (OSError, subprocess.SubprocessError):
            print("Warning: n8n workflows were not exported")

        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(database, "database.sql")
            if workflows.exists():
                archive.write(workflows, "n8n_workflows.json")
            # Code and pages. The .env file is left out because it holds passwords.
            for file in [*PROJECT.glob("*.py"), *PROJECT.glob("*.html")]:
                archive.write(file, file.name)
            for file in (PROJECT / "uploads").glob("*"):
                archive.write(file, f"uploads/{file.name}")

    print(f"Backup saved: {target}")


if __name__ == "__main__":
    main()
