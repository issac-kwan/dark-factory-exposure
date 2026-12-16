# Shared counter

From this directory, build and start the service with one command:

```sh
docker build -t toy-stage-1 . && docker run --rm -p 8080:8080 toy-stage-1
```

The service binds `0.0.0.0`, uses `PORT` (default `8080`), and starts at zero
each time the process starts. It uses only Python's standard library and needs
no network access at runtime. To change the port, pass `-e PORT=9090` and
`-p 9090:9090` to `docker run`.

Public API:

| Method | Path | Response |
| --- | --- | --- |
| GET | `/health` | `200 {"status":"ok"}` |
| GET | `/counter` | `200 {"value":N}` |
| POST | `/counter/increment` | `200 {"value":N+1}`; accepts an empty body or `{}` |
| POST | `/_test/reset` | `204`, empty body; replaces the value with the integer in `{"value":7}` |

All clients share one counter. Reads, increments, and resets synchronize through
one lock. State is kept in memory and resets when the process restarts.

Run the implementation self-check with `python3 selfcheck.py`. This launches a
temporary process on a chosen `PORT` and checks HTTP responses, persistent
connections, repeated resets, and concurrent increments. To check a freshly
started container instead, use `python3 selfcheck.py --url http://127.0.0.1:8080`.
