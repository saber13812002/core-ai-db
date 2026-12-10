import json, urllib.request, urllib.error, os

WIKI_URL = "https://docs.ai.ismc.ir"
token = json.load(open(os.path.expanduser("~/.wikijs-mcp/api_token.json")))["token"]

with open(r"C:\Users\s.tabatabaei\Documents\saberprojects\core-ai-db\plans\api-usage-guide.md", "r", encoding="utf-8") as f:
    content = f.read()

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

# Get current tags for page 41
result = gql("""
query($id: Int!) { pages { single(id: $id) { id title tags { tag } } } }
""", {"id": 41})

print(f"Current page: {json.dumps(result, indent=2)}")
tags = [t["tag"] for t in result.get("data", {}).get("pages", {}).get("single", {}).get("tags", [])]
print(f"Tags: {tags}")

# Update with tags included
result = gql("""
mutation($id: Int!, $tags: [String]!, $content: String!, $title: String!) {
  pages {
    update(id: $id, tags: $tags, content: $content, title: $title) {
      responseResult { succeeded errorCode message }
      page { id path title }
    }
  }
}
""", {
    "id": 41,
    "tags": tags if tags else ["api"],
    "content": content,
    "title": "Core AI DB — راهنمای استفاده (API، دیتابیس، گرافانا)"
})

print(f"\nUpdate result: {json.dumps(result, indent=2)}")

if result.get("data", {}).get("pages", {}).get("update", {}).get("responseResult", {}).get("succeeded"):
    page = result["data"]["pages"]["update"]["page"]
    print(f"\nSUCCESS! Page updated: {page['title']}")
    print(f"URL: {WIKI_URL}/{page['path']}")
else:
    print(f"\nFAILED")
