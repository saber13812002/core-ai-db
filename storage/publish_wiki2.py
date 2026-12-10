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

# Try update with just content, no description
result = gql("""
mutation ($id: Int!, $content: String!) {
  pages {
    update(id: $id, content: $content) {
      responseResult { succeeded errorCode message }
    }
  }
}
""", {"id": 41, "content": content})

print(f"Update (content only): {json.dumps(result, indent=2)}")

# If that works, try with title change
if result.get("data", {}).get("pages", {}).get("update", {}).get("responseResult", {}).get("succeeded"):
    print("\nContent updated successfully!")
    
    # Now update title too
    result2 = gql("""
    mutation ($id: Int!, $title: String!) {
      pages {
        update(id: $id, title: $title) {
          responseResult { succeeded errorCode message }
        }
      }
    }
    """, {"id": 41, "title": "Core AI DB — راهنمای استفاده (API، دیتابیس، گرافانا)"})
    print(f"\nTitle update: {json.dumps(result2, indent=2)}")
else:
    # Try a minimal test - just update with a tiny content to see if the issue is content-specific
    result2 = gql("""
    mutation {
      pages {
        update(id: 41, content: "test") {
          responseResult { succeeded errorCode message }
        }
      }
    }
    """)
    print(f"\nMinimal update: {json.dumps(result2, indent=2)}")
