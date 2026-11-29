import hashlib
import io
import os
import tempfile
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://archive.ics.uci.edu/static/public/350/default%2Bof%2Bcredit%2Bcard%2Bclients.zip"


def atomic_bytes(path, contents):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as staged:
        temporary = Path(staged.name)
        staged.write(contents)
        staged.flush()
        os.fsync(staged.fileno())
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def fetch():
    destination = ROOT / "data/raw"
    destination.mkdir(parents=True, exist_ok=True)
    with urlopen(
        Request(
            SOURCE,
            headers={"User-Agent": "CreditModelValidation/1.0 educational portfolio"},
        ),
        timeout=90,
    ) as response:
        raw = response.read()
    archive = destination / "uci-credit-default.zip"
    if (
        hashlib.sha256(raw).hexdigest()
        != "56c885f84457f6680f8438f02bfcdac9579323d8a94465ee5f26e32baa727602"
    ):
        raise ValueError(
            "Download differs from the accepted public snapshot; existing source preserved"
        )
    with ZipFile(io.BytesIO(raw)) as zipped:
        names = [name for name in zipped.namelist() if name.lower().endswith(".xls")]
        if len(names) != 1:
            raise ValueError("Expected one published XLS source")
        workbook = zipped.read(names[0])
    if (
        hashlib.sha256(workbook).hexdigest()
        != "30c6be3abd8dcfd3e6096c828bad8c2f011238620f5369220bd60cfc82700933"
    ):
        raise ValueError("Workbook differs from the accepted public snapshot")
    atomic_bytes(archive, raw)
    atomic_bytes(destination / "credit-default.xls", workbook)
    manifest = {
        "publisher": "UCI Machine Learning Repository",
        "creator": "I-Cheng Yeh",
        "dataset": "Default of Credit Card Clients",
        "dataset_id": 350,
        "catalogue_url": "https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients",
        "doi": "https://doi.org/10.24432/C55S3H",
        "source_url": SOURCE,
        "licence": "Creative Commons Attribution 4.0 International",
        "licence_url": "https://creativecommons.org/licenses/by/4.0/",
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "archive_file": "data/raw/uci-credit-default.zip",
        "archive_sha256": hashlib.sha256(raw).hexdigest(),
        "workbook_file": "data/raw/credit-default.xls",
        "workbook_sha256": hashlib.sha256(workbook).hexdigest(),
        "archive_member": names[0],
        "archive_bytes": len(raw),
        "workbook_bytes": len(workbook),
        "population": "Historical credit-card clients in Taiwan; 30,000 de-identified rows",
        "vintage": "Payment/bill histories April–September 2005. Default-payment target is the published next-period label; no individual outcome dates are supplied.",
        "dataset_citation": "Yeh, I. (2009). Default of Credit Card Clients [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C55S3H",
        "use": "Educational model evaluation, not a lending-decision system or Canadian borrower validation.",
    }
    atomic_bytes(
        ROOT / "data/source-manifest.json",
        (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    )
    print(
        json.dumps(
            {
                "archive_bytes": len(raw),
                "workbook_bytes": len(workbook),
                "sha256": manifest["workbook_sha256"],
            }
        )
    )


if __name__ == "__main__":
    fetch()
