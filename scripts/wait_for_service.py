import time
from urllib.request import urlopen

for attempt in range(60):
    try:
        with urlopen("http://127.0.0.1:8791/health", timeout=1) as response:
            if response.status == 200:
                break
    except OSError:
        time.sleep(0.25)
else:
    raise SystemExit("Local service did not become ready")
