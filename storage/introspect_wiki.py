import json, urllib.request, urllib.error, os

token = json.load(open(os.path.expanduser("~/.wikijs-mcp/api_token.json")))["token"]
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

def gql(query):
    data = json.dumps({"query": query}).encode()
    req = urllib.request.Request("https://docs.ai.ismc.ir/graphql", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode())

# Check pages query arguments
result = gql("""
{
  __type(name: "Query") {
    fields {
      name
      args {
        name
        type { name kind ofType { name } }
      }
    }
  }
}
""")
pages_fields = [f for f in result.get("data", {}).get("__type", {}).get("fields", []) if f["name"] == "pages"]
print("=== Query.pages args ===")
for f in pages_fields:
    for a in f["args"]:
        t = a["type"]
        tname = t.get("name") or (t.get("ofType") or {}).get("name") or t.get("kind", "?")
        print(f"  {a['name']}: {tname}")

# Check PageMutation.create arguments
result = gql("""
{
  __type(name: "PageMutation") {
    fields {
      name
      args {
        name
        type { name kind ofType { name kind ofType { name } } }
      }
    }
  }
}
""")
print("\n=== PageMutation fields ===")
for f in result.get("data", {}).get("__type", {}).get("fields", []):
    argstr = ", ".join(
        f"{a['name']}: {a['type'].get('name') or (a['type'].get('ofType') or {}).get('name') or a['type'].get('kind','?')}"
        for a in f["args"]
    )
    print(f"  {f['name']}({argstr})")

# Check the singleByPath field
result = gql("""
{
  __type(name: "Page") {
    fields {
      name
      args { name type { name kind } }
    }
  }
}
""")
print("\n=== Page fields (with args) ===")
for f in result.get("data", {}).get("__type", {}).get("fields", []):
    if f["name"] in ("singleByPath", "id", "title", "path", "content"):
        argstr = ", ".join(f"{a['name']}: {a['type'].get('name') or a['type'].get('kind','?')}" for a in f["args"])
        print(f"  {f['name']}({argstr})")
