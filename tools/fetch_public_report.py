"""Download the official report used for the bundled observations."""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import subprocess

URL = 'https://www.icegate.gov.in/sites/default/files/2022-12/ICEGATE%202.0%20live%20locations%20B1234.pdf'
EXPECTED_SHA256 = '125c0a3c5e9bd870abe76ee695d9cedaab8e27ae25f636d1d20f94465b4365d4'
DESTINATION = Path(__file__).resolve().parents[1] / "reference-downloads/icegate-locations.pdf"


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
