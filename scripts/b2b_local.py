import pgserver, uvicorn, os, sys, tempfile

sys.path.insert(0, os.getcwd())
tmp = tempfile.TemporaryDirectory()
pg = pgserver.get_server(tmp.name)
os.environ.update(
    DATABASE_URL=pg.get_uri(),
    ADMIN_USERNAME="demo",
    ADMIN_INITIAL_PASSWORD="local-demo-pass-123",
    PUBLIC_ORIGIN="https://catalog.test",
)
uvicorn.run(
    "app:app",
    host="127.0.0.1",
    port=8443,
    ssl_keyfile="/tmp/tgg.key",
    ssl_certfile="/tmp/tgg.crt",
)
