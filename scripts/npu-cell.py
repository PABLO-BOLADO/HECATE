#!/usr/bin/env python3
"""The engine of a cell that runs on the neural processor, the integrated GPU or the CPU.

The vision's point 2 asks every cell to get the most out of its hardware, the NPU included.
The engine of a text cell (`llama-server`) does not use an NPU. This is a small engine that
does: it loads a model in OpenVINO form on the device it is told and answers in the chat
dialect, so that a node takes it as it takes any remote engine and the model becomes one more
cell of the tissue:

    python scripts/npu-cell.py --model <dir of an OpenVINO model> --device NPU --port 19060
    hecate-node serve --node-id npu --model phi-3.5-mini --backend remote \\
        --backend-endpoint http://127.0.0.1:19060/v1 --role multipotential …

`--device` is what OpenVINO calls it: `NPU`, `GPU.0` (the integrated GPU), `CPU`. One answer is
generated at a time: the device is one.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MAX_PROMPT_TOKENS = 2048


def messages_of(asked: dict[str, Any]) -> list[dict[str, str]]:
    """The conversation of a request, with the text of every part and nothing else."""
    out = []
    for message in asked.get("messages") or []:
        content = message.get("content")
        if isinstance(content, list):
            content = "\n".join(
                str(part.get("text", "")) for part in content if part.get("type") == "text"
            )
        out.append({"role": str(message.get("role") or "user"), "content": str(content or "")})
    return out


def completion(model: str, text: str, tokens: int) -> dict[str, Any]:
    """An answer in the chat dialect."""
    return {
        "object": "chat.completion",
        "model": model,
        "choices": [
            {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}
        ],
        "usage": {"completion_tokens": tokens},
    }


class Engine:
    """One model on one device, asked one question at a time."""

    def __init__(self, model: str, device: str, cache: str | None) -> None:
        import openvino_genai as genai  # noqa: PLC0415 - heavy, and only the server needs it

        self._genai = genai
        options: dict[str, Any] = {}
        if device.upper() == "NPU":
            options["MAX_PROMPT_LEN"] = MAX_PROMPT_TOKENS
        if cache:
            options["CACHE_DIR"] = cache
        started = time.monotonic()
        self._pipe = genai.LLMPipeline(model, device, **options)
        self._tokenizer = self._pipe.get_tokenizer()
        self._one_at_a_time = threading.Lock()
        self.loaded_in = time.monotonic() - started

    def answer(self, messages: list[dict[str, str]], max_tokens: int) -> tuple[str, int]:
        config = self._genai.GenerationConfig()
        config.max_new_tokens = max(1, max_tokens)
        prompt = self._tokenizer.apply_chat_template(messages, add_generation_prompt=True)
        with self._one_at_a_time:
            result = self._pipe.generate([prompt], config)
        text = str(result.texts[0])
        tokens = int(result.perf_metrics.get_num_generated_tokens())
        return text, tokens


def door(engine: Engine, name: str) -> type[BaseHTTPRequestHandler]:
    """The handler of the engine's door."""

    class Door(BaseHTTPRequestHandler):
        def log_message(self, *_: object) -> None:
            return

        def _send(self, status: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            self._send(200, {"object": "list", "data": [{"id": name, "object": "model"}]})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            try:
                asked = json.loads(self.rfile.read(length).decode("utf-8"))
            except json.JSONDecodeError:
                self._send(400, {"error": {"message": "the body is not JSON"}})
                return
            try:
                text, tokens = engine.answer(
                    messages_of(asked), int(asked.get("max_tokens") or 256)
                )
            except RuntimeError as error:
                self._send(500, {"error": {"message": str(error)[:300]}})
                return
            self._send(200, completion(name, text, tokens))

    return Door


def self_test() -> int:
    """What can be checked without a device."""
    asked = {
        "messages": [
            {"role": "system", "content": "Briefly."},
            {"role": "user", "content": [{"type": "text", "text": "2+2?"}, {"type": "image_url"}]},
        ]
    }
    assert messages_of(asked) == [
        {"role": "system", "content": "Briefly."},
        {"role": "user", "content": "2+2?"},
    ]
    reply = completion("m", "4", 1)
    assert reply["choices"][0]["message"]["content"] == "4"
    assert reply["usage"]["completion_tokens"] == 1
    print("self-test: ok")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", help="the directory of a model in OpenVINO form")
    parser.add_argument("--device", default="NPU", help="NPU, GPU.0, CPU: as OpenVINO names it")
    parser.add_argument("--port", type=int, default=19060)
    parser.add_argument("--name", default="", help="the name the model is listed under")
    parser.add_argument("--cache", help="where the compiled model is kept between starts")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if not args.model:
        parser.error("--model is needed")
    engine = Engine(args.model, args.device, args.cache)
    name = args.name or args.model.rstrip("/\\").replace("\\", "/").rsplit("/", 1)[-1]
    print(
        f"{name} on {args.device}, loaded in {engine.loaded_in:.0f} s: "
        f"http://127.0.0.1:{args.port}/v1",
        flush=True,
    )
    ThreadingHTTPServer(("127.0.0.1", args.port), door(engine, name)).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
