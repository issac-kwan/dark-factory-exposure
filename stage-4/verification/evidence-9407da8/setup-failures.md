# Preserved setup failures

The initial sandbox command denied Docker socket access. The initial checks-directory mkdir was also blocked because that path is outside the writable workspace. These were environmental denials; the same concrete driver commands ran successfully through normal explicit approvals. No permission bypass was used.

The first container build/start driver successfully built the exact image and started the constrained container, then its host request to `http://127.0.0.1:18081/health` failed with `urllib.error.URLError: <urlopen error [Errno 61] Connection refused>` after the polling deadline. Docker inspect showed `18123/tcp: []` on the internal network. Internal Docker networking suppresses the host published port in this tested configuration.

The service itself was subsequently reached from a separate client on the same internal network, and its own loopback health returned `b'{"status":"ok"}'`. The outbound check returned errno 101 (ENETUNREACH). The driver was corrected to probe readiness inside the exact service container. No service source change was made for this setup correction. The failed first host startup measurement is excluded from service timing conclusions; successful measured restarts remain separately preserved.

All phase logs and local raw evidence remain in the paths recorded by the provenance and manifest. The final service container is stopped, and its writable disk is retained.
