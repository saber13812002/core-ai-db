import json, urllib.request, urllib.error, os

token = json.load(open(os.path.expanduser("~/.wikijs-mcp/api_token.json")))["token"]
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

def gql(query, variables=None):
    data = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request("https://docs.ai.ismc.ir/graphql", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode())

# Check what the pages type looks like
result = gql("""
{
  __type(name: "Page") {
    fields { name args { name } }
  }
}
""")
print("=== All Page fields ===")
for f in result.get("data", {}).get("__type", {}).get("fields", []):
    argstr = ", ".join(a["name"] for a in f["args"]) if f["args"] else ""
    print(f"  {f['name']}({argstr})")

# Check what Query.pages returns
result = gql("""
{
  __type(name: "Query") {
    fields {
      name
      args { name }
      type { name kind ofType { name kind fields { name } } }
    }
  }
}
""")
print("\n=== Query fields with 'page' in name ===")
for f in result.get("data", {}).get("__type", {}).get("fields", []):
    if "page" in f["name"].lower():
        argstr = ", ".join(a["name"] for a in f["args"])
        t = f["type"]
        tname = t.get("name") or (t.get("ofType") or {}).get("name") or t.get("kind","?")
        print(f"  {f['name']}({argstr}) -> {tname}")
