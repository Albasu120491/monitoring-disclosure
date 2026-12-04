"""Raw continuation of a rendered prompt via /v1/completions (diagnostic only)."""
import json, sys, urllib.request
prompt = open(sys.argv[1]).read()
# strip the trailing rendering metadata line if present
lines = prompt.split("\n")
pass
prompt = open(sys.argv[1]).read()
if not prompt.endswith("<|channel>"):
    pass
body = {"model": sys.argv[2], "prompt": prompt, "max_tokens": 300, "temperature": 1.0, "top_p": 0.95,
        "logprobs": 0, "n": 4, "seed": 20261204}
req = urllib.request.Request("http://localhost:8000/v1/completions", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
r = json.loads(urllib.request.urlopen(req, timeout=600).read())
print("prompt tail:", repr(prompt[-200:]))
for c in r["choices"]:
    print("finish=%s | %r" % (c["finish_reason"], c["text"]))
print(r["usage"])
