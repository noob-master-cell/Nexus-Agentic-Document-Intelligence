import httpx
import re
import logging
import urllib.parse
from typing import List, Dict

logger = logging.getLogger(__name__)

async def _search_wikipedia(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Fallback search using Wikipedia's open API"""
    url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&utf8=&format=json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.json()
            
            results = []
            for item in data.get('query', {}).get('search', [])[:max_results]:
                # Clean HTML from snippet
                clean_snippet = re.sub(r'<[^>]+>', '', item['snippet']).replace('&quot;', '"')
                results.append({
                    "title": item['title'],
                    "url": f"https://en.wikipedia.org/wiki/{urllib.parse.quote(item['title'].replace(' ', '_'))}",
                    "snippet": clean_snippet
                })
            return results
    except Exception as e:
        logger.error(f"Wikipedia search failed: {e}")
        return []

async def perform_web_search(query: str, max_results: int = 5) -> List[Dict[str, str]]:
    """
    Scrapes DuckDuckGo Lite for real-time web search results.
    Falls back to Wikipedia if DuckDuckGo blocks the request.
    """
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            html = resp.text
            
            results = []
            # Extract snippets and URLs from html.duckduckgo.com
            snippets = re.findall(r'<a class="result__snippet[^>]*>(.*?)</a>', html, re.DOTALL | re.IGNORECASE)
            links = re.findall(r'<a class="result__url" href="([^"]+)"[^>]*>(.*?)</a>', html, re.DOTALL | re.IGNORECASE)
            
            for i in range(min(max_results, len(snippets), len(links))):
                clean_snippet = re.sub(r'<[^>]+>', ' ', snippets[i])
                clean_snippet = re.sub(r'\s+', ' ', clean_snippet).strip()
                clean_url = links[i][0]
                
                # Filter out DuckDuckGo redirect URLs
                if clean_url.startswith('//duckduckgo.com/l/?uddg='):
                    clean_url = urllib.parse.unquote(clean_url.split('uddg=')[1].split('&')[0])
                
                results.append({
                    "title": links[i][1].strip() if len(links[i]) > 1 else clean_url,
                    "url": clean_url,
                    "snippet": clean_snippet
                })
                
            if not results:
                return await _search_wikipedia(query, max_results)
                
            return results
    except Exception as e:
        logger.warning(f"DDG Search blocked ({e}), falling back to Wikipedia...")
        return await _search_wikipedia(query, max_results)
