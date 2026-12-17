# Run Exposure Stage 2

From this directory, build and start the complete offline API and dashboard:

```sh
docker build -t exposure-stage-2 . && docker run --name exposure-stage-2 -e PORT=8080 -p 8080:8080 exposure-stage-2
```

Open `http://localhost:8080/dashboard`. The page loads all assets from this service;
no external fonts, scripts, services or runtime network access are needed.
Initialize the fleet using the specified `POST /_test/reset` document. Enter its
operations token to read the dashboard. `GET /health` responds after durable
recovery. `PORT` selects the listening port.

The image uses Python 3.12 and its standard library. `DATA_DIR` defaults to
`/app/data`; SQLite state survives `docker restart`, including abrupt process
termination. To retain it when replacing a container, add
`-v exposure-stage2-state:/app/data` to `docker run`. Use one service process per
database. A Stage 1 SQLite directory is not a migration interface: import a real
Stage 1 `GET /_test/export` document through `POST /_test/import`.

## Architecture

The Stage 1 folder is frozen. This service extends its copy with package keys
`(ecosystem, name)` and `versions.py`, which separates semantic version identity
and ordering from original release, scan and range spelling. Wren deliberately
orders numeric prerelease identifiers newer than alphanumeric identifiers, as
this specification requires. Heron epoch/zero-padding and crane digit-run
equivalence participate in release lookup, duplicates, yanks, ranges and slots.

The existing indexed range/risk calculations choose useful eligible targets.
Deterministic greedy groups share a non-plain package/semantic-target slot across
deployments. Selecting a group includes all eligible free joins; plain upgrades
take individual slots. Frozen deployments and yanked targets are excluded. Zero
and negative risk benefit do not prevent required slot filling. Planning never
changes installed software. Acknowledged writes and completed keyed refusals
commit to the serialized SQLite WAL/FULL journal before HTTP acknowledgement.

`legacy_domain.py` preserves the frozen Stage 1 replay logic. A genuine old export
is validated there, converted to plain packages, and retained as the migration
base alongside the new Stage 2 journal. Original completed responses remain in
their original shape/status, even after token rotation, restart and another
export/import. New responses carry ecosystems. Imports validate the versioned
envelope/checksum and replay before atomic durable replacement. Checksums provide
integrity/consistency validation rather than authentication.

Bundled `dashboard/` assets implement the required DOM contract, same-origin
requests, auth failure clearing, filter/refresh retention and explicit empty/error
states. JSON integer tokens become decimal strings before browser parsing, so
large days/deadlines are displayed exactly. Fleet text uses safe DOM text nodes.

## Development checks

```sh
python3 -m unittest discover -s . -p 'test_*.py' -v
python3 scale_stage2.py
python3 benchmark.py --single-package
python3 migration_check.py
```

`migration_check.py` runs only its own frozen Stage 1 subprocess with `python -B`
and a temporary data directory, captures an actual HTTP export, and checks every
completed old success/refusal, rotations, continuation and Stage 2 restart. It
does not modify Stage 1 files. The captured fixture/provenance is in
`dev-evidence/` and contains synthetic test tokens only.

The optional local browser development check needs the existing participant
package's Playwright environment/browser cache:

```sh
<official-package>/.venv/bin/python browser_check.py
```

It writes local desktop/mobile/auth/empty screenshots and a compact report under
`dev-evidence/`. Those are implementer checks; independent exact-image Docker and
browser verification plus the coordinator's cumulative isolated harness remain
separate acceptance evidence. The copied `verification/` files describe Stage 1
history until the reviewer adds a Stage 2 verdict. The journal is not compacted;
recovery/import costs grow with retained history. No global optimizer or minimum
quarter-loss claim is made.
