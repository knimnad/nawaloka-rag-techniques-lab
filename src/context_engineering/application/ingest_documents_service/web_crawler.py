"""
Web crawler service for extracting content from websites.

Provides:
- NawalokaWebCrawler: Playwright-based async crawler for JS-rendered sites
- Content extraction with BeautifulSoup
- Markdown conversion with markdownify
- Polite crawling with depth control and rate limiting
"""

from typing import List, Dict, Any, Set
from collections import deque
import re
import asyncio
from urllib.parse import urljoin, urlparse

from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
from markdownify import markdownify as md


class NawalokaWebCrawler:
    """
    Async web crawler using Playwright for JavaScript-rendered content.

    Features:
    - Respects depth limits and exclude patterns
    - Handles SPA/React apps with proper JS rendering waits
    - Extracts clean markdown content
    - Discovers internal links for BFS traversal
    - Polite crawling with configurable delays

    Usage:
        crawler = NawalokaWebCrawler(
            base_url="https://www.nawaloka.com",
            max_depth=3,
            exclude_patterns=["/login", "/admin"]
        )
        documents = crawler.crawl(start_urls)
    """

    def __init__(self, base_url: str, max_depth: int, exclude_patterns: List[str]):
        self.base_url = base_url
        self.max_depth = max_depth
        self.exclude_patterns = exclude_patterns
        self.visited: Set[str] = set()
        self.documents: List[Dict[str, Any]] = []

    def should_crawl(self, url: str) -> bool:
        """Check if URL should be crawled based on rules."""
        if url in self.visited:
            return False

        # Must be within base domain
        if not url.startswith(self.base_url):
            return False

        # Check exclude patterns
        for pattern in self.exclude_patterns:
            if pattern in url:
                return False

        # Skip media files
        if re.search(r'\.(jpg|jpeg|png|gif|pdf|zip|exe)$', url, re.I):
            return False

        return True

    def extract_content(self, soup: BeautifulSoup, url: str) -> Dict[str, Any]:
        """
        Extract clean content from HTML soup.

        Returns dict with:
        - title: Page title
        - headings: List of h1-h4 text
        - content: Clean markdown
        - links: List of internal URLs
        """
        # Remove noise elements
        for element in soup(["script", "style", "nav", "footer", "aside", "noscript", "iframe"]):
            element.decompose()

        # Get title
        title = soup.title.string if soup.title else url.split("/")[-1]
        title = title.strip() if title else "Untitled"

        # Extract headings
        headings = [h.get_text(strip=True) for h in soup.find_all(['h1', 'h2', 'h3', 'h4'])]

        # Extract links
        links = []
        for a in soup.find_all('a', href=True):
            href = a.get('href', '')
            if not href:
                continue

            # Make absolute URL
            if href.startswith('/'):
                href = self.base_url + href
            elif not href.startswith('http'):
                href = urljoin(url, href)

            # Only include internal links
            if href.startswith(self.base_url):
                # Remove fragments and query params
                href = href.split('#')[0].split('?')[0]
                if href and href != url:
                    links.append(href)

        # Find main content (try different selectors for React/SPA)
        main_content = (
            soup.find('div', {'id': 'root'}) or
            soup.find('main') or
            soup.find('article') or
            soup.find('div', {'class': re.compile('content|main|container', re.I)}) or
            soup.body
        )

        if main_content:
            content_md = md(str(main_content), heading_style="ATX")
        else:
            content_md = md(str(soup), heading_style="ATX")

        # Clean up markdown
        content_md = re.sub(r'You need to enable JavaScript.*?\.', '', content_md, flags=re.IGNORECASE)
        content_md = re.sub(r'\n{3,}', '\n\n', content_md)
        content_md = content_md.strip()

        return {
            "title": title,
            "headings": headings,
            "content": content_md,
            "links": list(set(links))
        }

    async def crawl_async(self, start_urls: List[str], request_delay: float = 2.0) -> List[Dict[str, Any]]:
        """
        BFS crawl with Playwright for JS rendering.

        Args:
            start_urls: List of seed URLs to start crawling
            request_delay: Seconds to wait between requests (politeness)

        Returns:
            List of document dicts with url, title, content, links, depth_level
        """
        queue = deque([(url, 0) for url in start_urls])

        async with async_playwright() as p:
            # Launch browser (headless mode)
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            page.set_default_timeout(30000)  # Sync API: do not await

            while queue:
                url, depth = queue.popleft()

                if depth > self.max_depth or not self.should_crawl(url):
                    continue

                try:
                    print(f"ðŸ” [{depth}] {url}")
                    self.visited.add(url)

                    # Navigate and wait for page load
                    await page.goto(url, wait_until="domcontentloaded", timeout=60000)

                    # Wait for React/SPA to render
                    try:
                        await page.wait_for_selector("body", timeout=10000)
                        await page.wait_for_timeout(3000)  # Additional wait

                        # Scroll to trigger lazy loading
                        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                        await page.wait_for_timeout(1000)
                    except Exception:
                        # Fallback: just wait longer
                        await page.wait_for_timeout(5000)

                    # Get rendered HTML
                    html = await page.content()
                    soup = BeautifulSoup(html, 'html.parser')

                    # Extract content
                    doc_data = self.extract_content(soup, url)
                    doc_data['url'] = url
                    doc_data['depth_level'] = depth

                    # Only save if content is substantial
                    if len(doc_data['content']) >= 100:
                        self.documents.append(doc_data)
                        print(f"   âœ… Saved ({len(doc_data['content'])} chars, {len(doc_data['links'])} links found)")
                    else:
                        print(f"   âš ï¸  Skipped (content too short: {len(doc_data['content'])} chars)")

                    # Add links to queue if depth allows
                    if depth < self.max_depth:
                        queued_urls = {item[0] for item in queue}
                        links_added = 0
                        for link in doc_data['links']:
                            if link not in self.visited and link not in queued_urls:
                                queue.append((link, depth + 1))
                                queued_urls.add(link)
                                links_added += 1
                        if links_added > 0:
                            print(f"   ðŸ“Ž Added {links_added} new URLs to queue (depth {depth + 1})")

                    # Progress update
                    print(f"   ðŸ“Š Progress: {len(self.documents)} docs saved, {len(self.visited)} visited, {len(queue)} in queue")

                    # Polite delay
                    await asyncio.sleep(request_delay)

                except Exception as e:
                    error_msg = str(e)
                    if "404" in error_msg or "net::ERR_" in error_msg:
                        print(f"   âš ï¸  Page not found (404) - skipping")
                    else:
                        print(f"   âŒ Error: {error_msg[:100]}")
                    continue

            await browser.close()

        return self.documents

    def crawl(self, start_urls: List[str], request_delay: float = 2.0) -> List[Dict[str, Any]]:
        """
        Synchronous wrapper for async crawl (Jupyter + Windows compatible).

        Strategy:
        - On Windows: spawn a fresh thread so Playwright gets a clean
          ProactorEventLoop (no policy override â€” that breaks subprocess launching).
        - On non-Windows with a running loop (Jupyter): patch with nest_asyncio.
        - Otherwise: plain asyncio.run().

        Args:
            start_urls: List of seed URLs
            request_delay: Seconds between requests

        Returns:
            List of crawled documents
        """
        import sys
        import platform
        import concurrent.futures

        if platform.system() == 'Windows':
            # âœ… KEY FIX: Do NOT set WindowsSelectorEventLoopPolicy.
            #    Playwright needs ProactorEventLoop to launch Chrome subprocesses.
            #    A brand-new thread has no loop yet, so Python 3.8+ will
            #    automatically create a ProactorEventLoop â€” exactly what we need.
            def run_in_thread():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(
                        self.crawl_async(start_urls, request_delay)
                    )
                finally:
                    loop.close()

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(run_in_thread)
                return future.result()

        # Non-Windows -------------------------------------------------------
        try:
            loop = asyncio.get_running_loop()
            # We're inside a running loop (e.g. Jupyter on Mac/Linux)
            try:
                import nest_asyncio
            except ImportError:
                raise RuntimeError(
                    "nest_asyncio is required in Jupyter on non-Windows. "
                    "Run: pip install nest_asyncio"
                )
            nest_asyncio.apply(loop)
            return loop.run_until_complete(
                self.crawl_async(start_urls, request_delay)
            )
        except RuntimeError:
            # No running loop â€” safe to use asyncio.run()
            return asyncio.run(self.crawl_async(start_urls, request_delay))


__all__ = ['NawalokaWebCrawler']
