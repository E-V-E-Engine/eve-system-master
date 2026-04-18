import urllib.request
import urllib.parse
import re

def search_web(query: str) -> str:
    try:
        data = urllib.parse.urlencode({'q': query}).encode('utf-8')
        req = urllib.request.Request(
            'https://html.duckduckgo.com/html/', 
            data=data, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            html = resp.read().decode('utf-8')
            
        results = []
        snippets = re.findall(r'<a class="result__snippet[^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL)
        urls = re.findall(r'<a class="result__url" href="([^"]+)"[^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL)
        
        for i in range(min(5, len(snippets))):
            snippet = re.sub(r'<[^>]+>', '', snippets[i]).strip()
            # some minor cleanup of HTML entities
            snippet = snippet.replace('&#x27;', "'").replace('&quot;', '"').replace('<b>', '').replace('</b>', '')
            url_match = urls[i] if i < len(urls) else ("#", "")
            url = url_match[0]
            if 'uddg=' in url:
                url = urllib.parse.unquote(url.split('uddg=')[1].split('&')[0])
                
            results.append(f"Result {i+1}: {url}\n{snippet}\n")
            
        return "\n".join(results) if results else "No results found."
    except Exception as e:
        return f"Search error: {e}"

if __name__ == "__main__":
    print(search_web("latest news on ai"))
