"""Paid API run. Use evaluate.py for a free local re-score."""
import argparse
import concurrent.futures as futures
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import urllib.error
import urllib.request
import http.client

from sample import BASE, audit, load
from pipeline import EFFORTS, MODEL, STAGES, fingerprint, request, replay

ENDPOINT = "https://api.openai.com/v1/responses"
STOP = threading.Event()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def call(key, body):
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    opener = urllib.request.build_opener(NoRedirect())
    start = time.monotonic()
    for attempt in range(5):
        if STOP.is_set():
            raise RuntimeError("Stopped")
        try:
            with opener.open(req, timeout=135) as response:
                result = json.load(response)
            break
        except urllib.error.HTTPError as exc:
            try:
                info = json.loads(exc.read())["error"]
                code = str(info.get("code") or info.get("type") or "unknown")
                if not re.fullmatch(r"[a-z_0-9]{1,55}", code):
                    code = "unknown"
            except (ValueError, KeyError, TypeError, AttributeError):
                code = "unknown"
            if (exc.code not in (408, 409, 429, 500, 502, 503, 504)
                    or code in ("insufficient_quota", "billing_hard_limit_reached") or attempt == 4):
                raise RuntimeError(f"OpenAI HTTP {exc.code} ({code})") from None
        except (OSError, http.client.HTTPException, ValueError):
            if attempt == 4:
                raise RuntimeError("No valid API response after five attempts") from None
        STOP.wait(2 ** (attempt + 1))
    if result["status"] != "completed":
        raise RuntimeError("Response not complete: " + str(result.get("incomplete_details")))
    if (not result["model"].startswith(MODEL) or
            result.get("reasoning", {}).get("effort") != body["reasoning"]["effort"]):
        raise RuntimeError("Unexpected model or reasoning effort returned")
    text = "".join(c["text"] for m in result["output"] if m["type"] == "message"
                   for c in m["content"] if c["type"] == "output_text")
    if not text:
        raise RuntimeError("No structured output")
    usage = result["usage"]
    return {"stage": body["text"]["format"]["name"], "request_sha256": fingerprint(body),
            "model": result["model"], "effort": result["reasoning"]["effort"],
            "created_at": result["created_at"],
            "response_sha256": hashlib.sha256(result["id"].encode()).hexdigest(),
            "seconds": round(time.monotonic() - start, 3), "attempts": attempt + 1,
            "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
            "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens"),
            "output": json.loads(text)}


def process(key, root, item, schema, effort):
    path = root / effort / f"{item['id']:04}.json"
    path.parent.mkdir(exist_ok=True, parents=True)
    log = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    previous = {}
    for index, stage in enumerate(STAGES):
        if STOP.is_set():
            return
        body = request(stage, item["question"], schema, previous, effort)
        if index < len(log):
            if log[index]["request_sha256"] != fingerprint(body):
                raise ValueError("Checkpoint from a different prompt. Choose another output folder.")
        else:
            log.append(call(key, body))
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temporary.replace(path)
        previous[stage] = log[index]["output"]
    replay(item, schema, effort, log)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", action="store_true", help="Only the first question at both efforts")
    p.add_argument("--out", type=Path, default=BASE / "rerun")
    p.add_argument("--workers", type=int, default=16, choices=range(1, 33), metavar="1..32")
    args = p.parse_args()
    items, schemas = audit(), load("schemas.json")
    if args.pilot:
        items = items[:1]
    key = os.getenv("OPENAI_API_KEY") or getpass.getpass("OpenAI API key (hidden): ").strip()
    if not key:
        raise SystemExit("Missing API key.")
    jobs = [(r, e) for r in items for e in EFFORTS]
    print(f"{MODEL}, {len(jobs)} question/effort pairs. Reusing matching stage files.")
    with futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        tasks = {pool.submit(process, key, args.out, r, schemas[r["db"]], e): (r["id"], e)
                 for r, e in jobs}
        try:
            for n, task in enumerate(futures.as_completed(tasks), 1):
                task.result()
                if n <= 2 or n % 10 == 0 or n == len(tasks):
                    print(f"{n}/{len(tasks)} pairs complete", flush=True)
        except (Exception, KeyboardInterrupt) as exc:
            STOP.set()
            for future in tasks:
                future.cancel()
            raise SystemExit(f"Stopped. {exc} Resume with the same command.") from None
    print("Saved:", args.out)


if __name__ == "__main__":
    main()
