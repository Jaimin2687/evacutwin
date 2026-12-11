"""Download the official report used for the bundled observations."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import subprocess

URL = 'https://npp.gov.in/public-reports/cea/daily/fuel/26-11-2026/dailyCoal1-2026-11-26.pdf'
EXPECTED_SHA256 = '83ecf39001c9905e209767d921e10d17015f3886138509676cce3f911b50f633'
DESTINATION = Path(__file__).resolve().parents[1] / "reference-downloads" / 'cea-coal-stock-2026-11-26.pdf'


def main():
    DESTINATION.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=DESTINATION.parent, delete=False) as output:
        temporary = Path(output.name)
    try:
        subprocess.run(
            ["curl", "--fail", "--location", "--silent", "--show-error", "--max-time",
             "60", "--output", str(temporary), URL], check=True
        )
        with temporary.open("rb") as downloaded:
            digest = sha256()
            for chunk in iter(lambda: downloaded.read(65536), b""):
                digest.update(chunk)
        if digest.hexdigest() != EXPECTED_SHA256:
            raise ValueError("Report differs from the source used for the bundled observations.")
        temporary.replace(DESTINATION)
    finally:
        temporary.unlink(missing_ok=True)
    print(DESTINATION)


if __name__ == "__main__":
    main()
