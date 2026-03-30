"""
Simple synchronous web crawler using requests (works on Windows + Jupyter).
No Playwright, no async, no event loop issues.
"""

from typing import List, Dict, Any, Set
from collections import deque
import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md


class SimpleWebCrawler:
    """
    Synchronous web crawler using requests.
    Works reliably on Windows in Jupyter notebooks.
    """
    
    def __init__(self, base_url: str, max_depth: int, exclude_patterns: List[str]):
        self.base_url = base_url
        self.max_depth = max_depth
        self.exclude_patterns = exclude_patterns
        self.visited: Set[str] = set()
        self.documents: List[Dict[str, Any]] = []
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def should_crawl(self, url: str) -> bool:
        """Check if URL should be crawled."""
        if url in self.visited:
            return False
        
        parsed = urlparse(url)
        base_parsed = urlparse(self.base_url)
        
        if parsed.netloc != base_parsed.netloc:
            return False
        
        for pattern in self.exclude_patterns:
            if pattern in url:
                return False
        
        return True
    
    def normalize_url(self, url: str) -> str:
        """Remove fragments and trailing slashes."""
        parsed = urlparse(url)
        normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        if parsed.query:
            normalized += f"?{parsed.query}"
        return normalized.rstrip('/')
    
    def extract_links(self, soup: BeautifulSoup, current_url: str) -> List[str]:
        """Extract internal links."""
        links = []
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href']
            full_url = urljoin(current_url, href)
            normalized = self.normalize_url(full_url)
            
            if self.should_crawl(normalized):
                links.append(normalized)
        
        return links
    
    def extract_content(self, soup: BeautifulSoup, url: str) -> Dict[str, Any]:
        """Extract page content."""
        # Remove unwanted elements
        for element in soup.find_all(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        
        # Get title
        title = soup.find('title')
        title = title.get_text(strip=True) if title else urlparse(url).path
        
        # Get main content
        main_content = soup.find('main') or soup.find('article') or soup.find('body')
        
        if main_content:
            # Convert to markdown
            content_md = md(str(main_content), heading_style="ATX")
            # Clean up
            content_md = re.sub(r'\n{3,}', '\n\n', content_md)
            content_md = content_md.strip()
        else:
            content_md = ""
        
        # Extract links
        links = self.extract_links(soup, url)
        
        return {
            'title': title,
            'content': content_md,
            'links': links
        }
    
    def crawl(self, start_urls: List[str], request_delay: float = 2.0) -> List[Dict[str, Any]]:
        """
        BFS crawl with requests.
        
        Args:
            start_urls: List of seed URLs
            request_delay: Seconds between requests
        
        Returns:
            List of crawled documents
        """
        queue = deque([(url, 0) for url in start_urls])
        
        while queue:
            url, depth = queue.popleft()
            
            if depth > self.max_depth or not self.should_crawl(url):
                continue
            
            try:
                print(f"🔍 [{depth}] {url}")
                self.visited.add(url)
                
                # Fetch page
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                
                # Parse HTML
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Extract content
                doc_data = self.extract_content(soup, url)
                doc_data['url'] = url
                doc_data['depth_level'] = depth
                
                # Only save if content is substantial
                if len(doc_data['content']) >= 100:
                    self.documents.append(doc_data)
                    print(f"   ✅ Saved ({len(doc_data['content'])} chars, {len(doc_data['links'])} links found)")
                else:
                    print(f"   ⚠️  Skipped (content too short: {len(doc_data['content'])} chars)")
                
                # Add links to queue if depth allows
                if depth < self.max_depth:
                    links_added = 0
                    for link in doc_data['links']:
                        if link not in self.visited and link not in [item[0] for item in queue]:
                            queue.append((link, depth + 1))
                            links_added += 1
                    if links_added > 0:
                        print(f"   📎 Added {links_added} new URLs to queue (depth {depth + 1})")
                
                # Progress update
                print(f"   📊 Progress: {len(self.documents)} docs saved, {len(self.visited)} visited, {len(queue)} in queue")
                
                # Polite delay
                time.sleep(request_delay)
                
            except requests.RequestException as e:
                print(f"   ❌ Error: {str(e)[:100]}")
                continue
            except Exception as e:
                print(f"   ❌ Unexpected error: {str(e)[:100]}")
                continue
        
        return self.documents


__all__ = ['SimpleWebCrawler']
