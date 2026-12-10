import json, urllib.request, urllib.error, os

WIKI_URL = "https://docs.ai.ismc.ir"
token = json.load(open(os.path.expanduser("~/.wikijs-mcp/api_token.json")))["token"]

with open(r"C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\plans\api-usage-guide.md", "r", encoding="utf-8") as f:
    content = f.read()

print(f"Content: {len(content)} chars")

headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

def gql(query, variables=None):
    data = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(f"{WIKI_URL}/graphql", data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"HTTP {e.code}: {body[:300]}")
        return {"errors": [{"message": body[:200]}]}

# Update page 41 - query responseResult for success status
result = gql("""
mutation ($id: Int!, $content: String!) {
  pages {
    update(id: $id, content: $content, description: "Core AI DB - usage guide: API, database, Grafana") {
      responseResult {
        succeeded
        errorCode
        slug
        message
      }
      page {
        id
        title
        path
      }
    }
  }
}
""", {"id": 41, "content": content})

print(f"\nFull result: {json.dumps(result, indent=2)}")

if result.get("errors"):
    print(f"\nGRAPHQL ERRORS: {result['errors']}")
else:
    update = result["data"]["pages"]["update"]
    rr = update.get("responseResult", {})
    print(f"\nSuccess: {rr.get('succeeded')}")
    print(f"Error code: {rr.get('errorCode')}")
    print(f"Message: {rr.get('message')}")
    page = update.get("page")
    if page:
        print(f"Page: {page['title']} -> {WIKI_URL}/{page['path']}")
