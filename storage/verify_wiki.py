import json, urllib.request, os

WIKI_URL = "https://docs.ai.ismc.ir"
token = json.load(open(os.path.expanduser("~/.wikijs-mcp/api_token.json")))["token"]
headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

def gql(query, variables=None):
    data = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(f"{WIKI_URL}/graphql", data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())

# Verify the page
result = gql("query($id: Int!) { pages { single(id: $id) { id title path tags { tag } } } }", {"id": 41})
pg = result["data"]["pages"]["single"]
print(f"Wiki page: {pg['id']}")
print(f"Title: {pg['title']}")
print(f"Path: {pg['path']}")
print(f"Tags: {[t['tag'] for t in pg['tags']]}")
print(f"URL: {WIKI_URL}/{pg['path']}")
