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

# Check PageQuery type
result = gql("""
{
  __type(name: "PageQuery") {
    fields {
      name
      args { name type { name kind } }
    }
  }
}
""")
print("=== PageQuery fields ===")
for f in result.get("data", {}).get("__type", {}).get("fields", []):
    argstr = ", ".join(
        f"{a['name']}: {a['type'].get('name') or a['type'].get('kind','?')}"
        for a in f["args"]
    )
    print(f"  {f['name']}({argstr})")
