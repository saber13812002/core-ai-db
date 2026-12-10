import json, urllib.request, urllib.error, os, sys

token = json.load(open(os.path.expanduser("~/.wikijs-mcp/api_token.json")))["token"]

# Try different endpoints
for path in ["api/v2", "api/graphql", "graphql", "api/v1", "api"]:
    url = f"https://docs.ai.ismc.ir/{path}"
    req = urllib.request.Request(url, data=b'{"query":"{ me { id } }"}', 
                                  headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
                                  method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode()
            print(f"OK {path}: {resp.status} - {body[:200]}")
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:200]
        print(f"FAIL {path}: {e.code}")
    except Exception as e:
        print(f"FAIL {path}: {e}")
