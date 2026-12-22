import argparse
import json
import os

from agent import demo_model, run
from chat import complete
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Order agent")


class Message(BaseModel):
    session: str = Field(min_length=1, max_length=80)
    question: str = Field(min_length=1, max_length=2000)


@app.post("/chat")
def chat(item: Message):
    def events():
        try:
            model = complete if os.getenv("AGENT_LIVE") == "1" else demo_model
            for event in run(
                item.question,
                session=item.session,
                model=model,
                db=os.getenv("SESSION_DB", "sessions.db"),
            ):
                yield f"event: {event['event']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception:
            yield 'event: error\ndata: {"message":"Agent failed"}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("question", nargs="?", default="查一下订单 A102")
    p.add_argument("--session", default="demo")
    p.add_argument("--live", action="store_true")
    args = p.parse_args()
    for event in run(
        args.question, session=args.session, model=complete if args.live else demo_model
    ):
        print(json.dumps(event, ensure_ascii=False))
