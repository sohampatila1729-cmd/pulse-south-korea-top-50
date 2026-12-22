"""Exercise the Streamlit server in process, including the actual CSV response."""
import asyncio
import csv
import io
from pathlib import Path
from urllib.parse import urlsplit

import streamlit as st
from streamlit.proto.BackMsg_pb2 import BackMsg
from streamlit.proto.ForwardMsg_pb2 import ForwardMsg

ROOT = Path(__file__).resolve().parents[1]
BASE = dict(asgi={"version":"3.0","spec_version":"2.3"}, http_version="1.1",
            server=("localhost",8501), client=("127.0.0.1",53001), root_path="",
            headers=[(b"host", b"localhost:8501")], query_string=b"")


async def get(app, path):
    request, response = asyncio.Queue(), asyncio.Queue()
    await request.put({"type":"http.request","body":b"","more_body":False})
    await app(dict(BASE,type="http",scheme="http",method="GET",path=path,raw_path=path.encode()),
              request.get,response.put)
    info = await response.get()
    assert info["status"] == 200, info
    payload = bytearray()
    while not response.empty():
        payload.extend((await response.get()).get("body",b""))
    return payload


async def main():
    app = st.App(str(ROOT / "app.py"))
    q, a = asyncio.Queue(), asyncio.Queue()
    server = asyncio.create_task(app({"type":"lifespan","asgi":{"version":"3.0"}},q.get,a.put))
    await q.put({"type":"lifespan.startup"})
    result = await a.get()
    assert result["type"]=="lifespan.startup.complete", result
    assert b"<html" in await get(app,"/")
    assert b"ok" in await get(app,"/_stcore/health")
    print("HTML and health OK", flush=True)
    messages, replies = asyncio.Queue(), asyncio.Queue()
    path = "/_stcore/stream"
    scope = dict(BASE,type="websocket",scheme="ws",path=path,raw_path=path.encode(), subprotocols=["streamlit"])
    ws = asyncio.create_task(app(scope,messages.get,replies.put))
    await messages.put({"type":"websocket.connect"})
    reply = await replies.get()
    assert reply["type"]=="websocket.accept", reply
    msg = BackMsg()
    msg.rerun_script.query_string=""
    await messages.put({"type":"websocket.receive","bytes":msg.SerializeToString()})
    downloads = []
    while True:
        reply = await replies.get()
        assert reply["type"] == "websocket.send",reply
        data = ForwardMsg.FromString(reply["bytes"])
        if data.HasField("delta"):
            elem = data.delta.new_element
            assert not elem.HasField("exception"), elem.exception.message
            if elem.HasField("download_button"):
                downloads.append(urlsplit(elem.download_button.url).path)
        if data.HasField("script_finished"):
            break
    assert len(downloads)==2, downloads
    for path, expected in zip(downloads,[822,19]):
        content = await get(app,path)
        rows = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        assert len(rows)==expected, len(rows)
        if expected == 822:
            assert sum(not r["momentum"] for r in rows) == 22
        else:
            assert rows[0]["Period"] == "2024-05-18"
            assert sum(int(r["Comparable days"]) for r in rows) == 548
            assert sum(int(r["Re-entries"]) for r in rows) == 822
        print(f"Export OK: {len(rows)} rows")
    await messages.put({"type":"websocket.disconnect","code":1000})
    await ws
    await q.put({"type":"lifespan.shutdown"})
    await server


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(),timeout=35))
